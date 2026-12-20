// 皇家城市製造分頁狀態、選品排序與量化指標（支援黑市出貨 & 預估市價折數批發）
import { getRoyalItemCost, computeSafeBatchBreakdown } from './utils.js?v=20261220b';

export function useRoyal(state, radar, specs = null) {
  const { computed } = window.Vue;
  const {
    equipments,
    costMode,
    royalBatchQty,
    qualityBenchmark,
    selectedRoyalCity,
    royalSortBy,
    royalSearchQuery,
    royalSelectedTier,
    royalSelectedMajorTier,
    royalSelectedEnchant,
    royalSelectedWorkshop,
    royalSelectedWorkshops,
    royalSelectedMajorTiers,
    royalSelectedEnchants,
    royalArtifactFilter,
    royalOnlyCraftable,
    royalCurrentPage,
    royalPageSize,
    royalPageInput,
    royalSellChannel,
    royalEmvDiscountPct,
    royalEmvTaxPct,
    customEmvPrices,
    editingEmvId,
    editingEmvPrice,
    copyTextWithFeedback,
  } = state;

  const {
    getItemPrice,
    getItemCost,
    getItemProfit,
    getItemJournalSubsidy,
    getSafeBatchQty,
    getItemSilverPerFocus,
    effectiveTaxPct,
  } = radar;

  const toggleRoyalWorkshop = (val) => {
    const idx = royalSelectedWorkshops.value.indexOf(val);
    if (idx > -1) royalSelectedWorkshops.value.splice(idx, 1);
    else royalSelectedWorkshops.value.push(val);
  };
  const resetRoyalWorkshops = () => { royalSelectedWorkshops.value = []; };

  const toggleRoyalMajorTier = (val) => {
    const idx = royalSelectedMajorTiers.value.indexOf(val);
    if (idx > -1) royalSelectedMajorTiers.value.splice(idx, 1);
    else royalSelectedMajorTiers.value.push(val);
  };
  const resetRoyalMajorTiers = () => { royalSelectedMajorTiers.value = []; };

  const toggleRoyalEnchant = (val) => {
    const idx = royalSelectedEnchants.value.indexOf(val);
    if (idx > -1) royalSelectedEnchants.value.splice(idx, 1);
    else royalSelectedEnchants.value.push(val);
  };
  const resetRoyalEnchants = () => { royalSelectedEnchants.value = []; };

  const countRoyalCraftableItems = computed(() => {
    return equipments.value.filter(e => (e.royal_craftable_qty !== undefined ? e.royal_craftable_qty >= 1 : e.royal_is_depth_sufficient !== false)).length;
  });

  const getRoyalBaseEmv = (item) => {
    if (!item) return 0;
    const custom = Number((customEmvPrices.value || {})[item.api_id] || 0);
    if (custom > 0) return custom;
    return Number(item.emv_price || 0);
  };

  const getRoyalEmvSourceInfo = (item) => {
    if (!item) return { label: '無估價', badgeClass: 'bg-gray-800 text-gray-400 border-gray-700', isManual: false };
    const custom = Number((customEmvPrices.value || {})[item.api_id] || 0);
    if (custom > 0) {
      return { label: '手動EMV', badgeClass: 'bg-amber-950/90 text-amber-300 border-amber-700/70', isManual: true };
    }
    if (item.emv_source === 'royal_median') {
      return {
        label: `皇家${item.emv_city_count || 1}城中位`,
        badgeClass: 'bg-emerald-950/80 text-emerald-300 border-emerald-700/60',
        isManual: false,
      };
    }
    if (item.emv_source === 'bm_fallback') {
      return { label: '黑市估價', badgeClass: 'bg-sky-950/80 text-sky-300 border-sky-700/60', isManual: false };
    }
    return { label: '無估價', badgeClass: 'bg-gray-800 text-gray-400 border-gray-700', isManual: false };
  };

  const getRoyalEffectiveTaxPct = () => {
    if (royalSellChannel.value === 'emv_discount') {
      return Math.max(0, Number(royalEmvTaxPct.value || 0));
    }
    return effectiveTaxPct.value;
  };

  const getRoyalEffectiveSellPrice = (item) => {
    if (!item) return 0;
    if (royalSellChannel.value === 'emv_discount') {
      const emv = getRoyalBaseEmv(item);
      if (emv <= 0) return 0;
      const pct = Math.max(1, Math.min(200, Number(royalEmvDiscountPct.value || 80)));
      return Math.round(emv * (pct / 100.0));
    }
    return getItemPrice(item);
  };

  const startEditEmv = (item) => {
    if (!item) return;
    editingEmvId.value = item.api_id;
    editingEmvPrice.value = getRoyalBaseEmv(item) || null;
  };

  const cancelEditEmv = () => {
    editingEmvId.value = null;
    editingEmvPrice.value = null;
  };

  const saveCustomEmv = (item, clear = false) => {
    if (!item) return;
    const next = { ...(customEmvPrices.value || {}) };
    if (clear) {
      delete next[item.api_id];
      customEmvPrices.value = next;
      cancelEditEmv();
      if (specs && specs.saveSpecsToFile) specs.saveSpecsToFile(false);
      copyTextWithFeedback(`已清除 ${item.name} 手動預估市價，恢復自動估算`, 'EMV 已重設');
      return;
    }
    const val = Math.round(Number(editingEmvPrice.value || 0));
    if (val <= 0) return;
    next[item.api_id] = val;
    customEmvPrices.value = next;
    cancelEditEmv();
    if (specs && specs.saveSpecsToFile) specs.saveSpecsToFile(false);
    copyTextWithFeedback(`${item.name} 預估市價已設為 ${val.toLocaleString()} 銀幣`, 'EMV 已鎖定');
  };

  const getRoyalSafeBatchInfo = (item) => {
    if (!item) {
      return { qty: 0, baseQty: 0, capitalCap: 0, craftableCap: 0, limitReason: '', formulaText: '' };
    }
    // 預估市價折賣為玩家/公會整批收購，不受黑市日均銷量歸零限制
    const effDailyVol = royalSellChannel.value === 'emv_discount'
      ? Math.max(item.daily_avg_vol || 0, Math.max(10, Number(royalBatchQty.value || 20)))
      : (item.daily_avg_vol || 0);
    return computeSafeBatchBreakdown({
      dailyVol: effDailyVol,
      unitCost: getRoyalItemCost(item, costMode.value === 'focus'),
      unitProfit: getRoyalItemProfit(item),
      craftableQty: item.royal_craftable_qty,
      bubbleRisk: royalSellChannel.value === 'emv_discount' ? 'stable' : (item.bubble_risk || 'stable'),
      safeBatchPct: state.safeBatchPct.value || 0.15,
      safeBatchCap: state.safeBatchCap.value,
    });
  };

  const getRoyalSafeBatchQty = (item) => getRoyalSafeBatchInfo(item).qty;

  const canAddRoyalBatch = (item) => getRoyalItemProfit(item) > 0 && getRoyalSafeBatchQty(item) > 0;

  const getRoyalItemProfit = (item) => {
    const p = getRoyalEffectiveSellPrice(item);
    if (p <= 0) return 0;
    const cost = getRoyalItemCost(item, costMode.value === 'focus');
    if (cost <= 0) return 0;
    const feeFactor = 1.0 - (getRoyalEffectiveTaxPct() / 100.0);
    const subsidy = getItemJournalSubsidy(item);
    return Math.round(p * feeFactor - cost + subsidy);
  };

  const getRoyalItemRoi = (item) => {
    const cost = getRoyalItemCost(item, costMode.value === 'focus');
    const profit = getRoyalItemProfit(item);
    if (cost <= 0) return '0.0';
    return ((profit / cost) * 100).toFixed(1);
  };

  const getRoyalExtraProfit = (item) => getRoyalItemProfit(item) - getItemProfit(item);

  const getRoyalCostSavingPct = (item) => {
    const c = getItemCost(item, costMode.value === 'focus');
    const rc = getRoyalItemCost(item, costMode.value === 'focus');
    if (c <= 0) return '0.0';
    const saving = c - rc;
    return saving > 0 ? ((saving / c) * 100).toFixed(1) : '0.0';
  };

  const getRoyalProfitBoostPct = (item) => {
    const p = getItemProfit(item);
    const extra = getRoyalExtraProfit(item);
    if (p > 0) return Math.round((extra / p) * 100);
    if (extra > 0) return 100;
    return 0;
  };

  const getRoyalDailyPotential = (item) => {
    const profit = getRoyalItemProfit(item);
    const dailyVol = item.daily_avg_vol || 0;
    if (profit <= 0 || dailyVol <= 0) return 0;
    return Math.round(profit * dailyVol);
  };

  const getRoyalCustomBatchProfit = (item) => {
    const profit = getRoyalItemProfit(item);
    const qty = royalBatchQty.value || 100;
    if (profit === 0 || qty <= 0) return 0;
    return Math.round(profit * qty);
  };

  const getRoyalDigestionDays = (item) => {
    if (!item || !item.daily_avg_vol) return 1;
    const qty = royalBatchQty.value || 100;
    const conservativeDaily = Math.max(1, item.daily_avg_vol * 0.4);
    return Math.max(1, Math.ceil(qty / conservativeDaily));
  };

  const getRoyalDigestionClass = (item) => {
    const days = getRoyalDigestionDays(item);
    if (days <= 2) return 'bg-emerald-950/80 text-emerald-300 border-emerald-700/60';
    if (days <= 5) return 'bg-amber-950/80 text-amber-300 border-amber-700/60';
    return 'bg-rose-950/80 text-rose-300 border-rose-700/60';
  };

  const getRoyalBatchProfit = (item) => {
    const profit = getRoyalItemProfit(item);
    const qty = getRoyalSafeBatchQty(item);
    if (profit <= 0 || qty <= 0) return 0;
    return Math.round(profit * qty);
  };

  const getRoyalSilverPerFocus = (item) => {
    if (!item) return 0.0;
    if (getItemSilverPerFocus) {
      const fCost = item.focus_cost || 0;
      const cNf = getRoyalItemCost(item, false);
      const cF = getRoyalItemCost(item, true);
      const diff = cNf - cF;
      if (fCost > 0 && diff > 0) return parseFloat((diff / fCost).toFixed(1));
      return getItemSilverPerFocus(item);
    }
    return 0.0;
  };

  const getRoyalRealisticPotential = (item) => getRoyalBatchProfit(item) * 2;

  const getRoyalQualityProfit = (item, q, isFocus, mode = 'benchmark') => {
    if (!item || !q) return 0;
    let price = 0;
    if (mode === 'instant') {
      price = q.eff_price || q.bm_price || 0;
    } else if (mode === 'history') {
      price = q.hist_avg_price || 0;
      if (price <= 0) {
        price = item.common_7d_avg || item.avg_price_7d || 0;
      }
    } else {
      if (qualityBenchmark.value === 'history_7d') {
        price = q.hist_avg_price || item.common_7d_avg || item.avg_price_7d || q.eff_price || 0;
      } else if (qualityBenchmark.value === 'compat_safe' && item.bubble_risk === 'high_risk') {
        price = q.hist_avg_price || item.common_7d_avg || item.avg_price_7d || 0;
      } else {
        price = q.eff_price || q.bm_price || (item.common_7d_avg || 0);
      }
    }
    if (price <= 0) return 0;
    const cost = getRoyalItemCost(item, isFocus);
    if (cost <= 0) return 0;
    const feeFactor = 1.0 - (effectiveTaxPct.value / 100.0);
    const subsidy = getItemJournalSubsidy(item);
    return Math.round(price * feeFactor - cost + subsidy);
  };

  const countRoyalNoFocus = computed(() => {
    const feeFactor = 1.0 - (getRoyalEffectiveTaxPct() / 100.0);
    return equipments.value.filter(e => {
      const p = getRoyalEffectiveSellPrice(e);
      if (p <= 0) return false;
      const cost = getRoyalItemCost(e, false);
      if (cost <= 0) return false;
      const subsidy = getItemJournalSubsidy(e);
      return Math.round(p * feeFactor - cost + subsidy) > 0;
    }).length;
  });

  const countRoyalFocus = computed(() => {
    const feeFactor = 1.0 - (getRoyalEffectiveTaxPct() / 100.0);
    return equipments.value.filter(e => {
      const p = getRoyalEffectiveSellPrice(e);
      if (p <= 0) return false;
      const costNoFocus = getRoyalItemCost(e, false);
      const costFocus = getRoyalItemCost(e, true);
      if (costFocus <= 0) return false;
      const subsidy = getItemJournalSubsidy(e);
      const profitNoFocus = Math.round(p * feeFactor - costNoFocus + subsidy);
      const profitFocus = Math.round(p * feeFactor - costFocus + subsidy);
      return profitNoFocus <= 0 && profitFocus > 0;
    }).length;
  });

  const countRoyalFocusTotal = computed(() => {
    const feeFactor = 1.0 - (getRoyalEffectiveTaxPct() / 100.0);
    return equipments.value.filter(e => {
      const p = getRoyalEffectiveSellPrice(e);
      if (p <= 0) return false;
      const costFocus = getRoyalItemCost(e, true);
      if (costFocus <= 0) return false;
      const subsidy = getItemJournalSubsidy(e);
      return Math.round(p * feeFactor - costFocus + subsidy) > 0;
    }).length;
  });

  const profitableRoyalCount = computed(() => equipments.value.filter(e => getRoyalItemProfit(e) > 0).length);

  const countRoyalProfitableCraftable = computed(() => {
    return equipments.value.filter(e => {
      const craftOk = (e.royal_craftable_qty !== undefined ? e.royal_craftable_qty >= 1 : e.royal_is_depth_sufficient !== false);
      return craftOk && getRoyalItemProfit(e) > 0;
    }).length;
  });

  const activeRoyalFilterTags = computed(() => {
    const tags = [];
    if (royalSellChannel.value === 'emv_discount') {
      tags.push(`銷售渠道：預估市價 ${royalEmvDiscountPct.value}% 批發 (稅 ${royalEmvTaxPct.value}%)`);
    } else {
      tags.push('銷售渠道：黑市出貨');
    }
    tags.push(royalOnlyCraftable.value ? '僅看產地現貨可造' : '含產地缺料裝備');
    tags.push(state.royalProfitFilter.value === 'all' ? '含虧損・無單品項' : '僅看可賺');
    tags.push(costMode.value === 'focus' ? '計算模式：下專注' : '計算模式：無專注');
    if (royalArtifactFilter.value !== 'all') {
      const artMap = { non_artifact: '僅無神器', artifact: '全部神器', rune: '符文神器', soul: '魂石神器', relic: '遺跡神器', avalon: '阿瓦隆神器' };
      tags.push(`神器:${artMap[royalArtifactFilter.value] || royalArtifactFilter.value}`);
    }
    if (selectedRoyalCity.value !== 'all') tags.push(`城市:${selectedRoyalCity.value}`);
    if (royalSelectedWorkshops.value && royalSelectedWorkshops.value.length > 0) {
      tags.push(`工坊:${royalSelectedWorkshops.value.join('+')}`);
    }
    if (royalSelectedMajorTiers.value && royalSelectedMajorTiers.value.length > 0) {
      tags.push(`階級:T${royalSelectedMajorTiers.value.join('/T')}`);
    }
    if (royalSelectedEnchants.value && royalSelectedEnchants.value.length > 0) {
      tags.push(`附魔:.${royalSelectedEnchants.value.join('/.')}`);
    }
    if (royalSearchQuery.value.trim()) tags.push(`關鍵字:${royalSearchQuery.value.trim()}`);
    return tags;
  });

  const royalAvgExtraProfit = computed(() => {
    const profitables = equipments.value.filter(e => getRoyalItemProfit(e) > 0);
    if (!profitables.length) return 0;
    const totalExtra = profitables.reduce((sum, e) => sum + getRoyalExtraProfit(e), 0);
    return Math.round(totalExtra / profitables.length);
  });

  const royalAvgCostSavingPct = computed(() => {
    const valid = equipments.value.filter(e => getItemCost(e, false) > 0);
    if (!valid.length) return '0.0';
    const totalPct = valid.reduce((sum, e) => sum + parseFloat(getRoyalCostSavingPct(e) || '0'), 0);
    return (totalPct / valid.length).toFixed(1);
  });

  const maxRoyalPotentialItem = computed(() => {
    let maxVal = 0;
    let bestName = '';
    let bestVol = 0;
    equipments.value.forEach(e => {
      const pot = getRoyalDailyPotential(e);
      if (pot > maxVal) {
        maxVal = pot;
        bestName = e.name;
        bestVol = e.daily_avg_vol || 0;
      }
    });
    return { potential: maxVal, name: bestName, vol: bestVol };
  });

  const filteredRoyalEquipments = computed(() => {
    let list = equipments.value;

    if (royalOnlyCraftable.value) {
      list = list.filter(e => {
        if (e.royal_craftable_qty !== undefined) {
          return e.royal_craftable_qty >= 1;
        }
        return e.royal_is_depth_sufficient !== false;
      });
    }

    if (selectedRoyalCity.value !== 'all') {
      list = list.filter(e => e.royal_city === selectedRoyalCity.value);
    }

    if (royalSelectedWorkshops.value && royalSelectedWorkshops.value.length > 0) {
      list = list.filter(e => {
        return royalSelectedWorkshops.value.some(w => {
          if (w === '工匠' || w === '冒險者配件') return e.cat === '工匠' || e.cat === '冒險者配件';
          return e.cat === w;
        });
      });
    } else if (royalSelectedWorkshop.value !== 'all') {
      list = list.filter(e => {
        if (royalSelectedWorkshop.value === '工匠' || royalSelectedWorkshop.value === '冒險者配件') {
          return e.cat === '工匠' || e.cat === '冒險者配件';
        }
        return e.cat === royalSelectedWorkshop.value;
      });
    }

    if (royalSelectedMajorTiers.value && royalSelectedMajorTiers.value.length > 0) {
      list = list.filter(e => {
        const baseT = e.tier.split('.')[0];
        return royalSelectedMajorTiers.value.includes(baseT) || royalSelectedMajorTiers.value.includes('T' + baseT);
      });
    } else if (royalSelectedMajorTier.value !== 'all') {
      list = list.filter(e => {
        const baseT = e.tier.split('.')[0];
        return baseT === royalSelectedMajorTier.value || ('T' + baseT) === royalSelectedMajorTier.value;
      });
    }

    if (royalSelectedEnchants.value && royalSelectedEnchants.value.length > 0) {
      list = list.filter(e => {
        const enc = e.tier.includes('.') ? e.tier.split('.')[1] : '0';
        return royalSelectedEnchants.value.includes(enc);
      });
    } else if (royalSelectedEnchant.value !== 'all') {
      list = list.filter(e => {
        const enc = e.tier.includes('.') ? e.tier.split('.')[1] : '0';
        return enc === royalSelectedEnchant.value;
      });
    }

    if (royalSelectedTier.value !== 'all') {
      list = list.filter(e => e.tier === royalSelectedTier.value || ('T' + e.tier) === royalSelectedTier.value);
    }

    if (royalArtifactFilter.value === 'non_artifact') {
      list = list.filter(e => !e.is_artifact);
    } else if (royalArtifactFilter.value === 'artifact') {
      list = list.filter(e => !!e.is_artifact);
    } else if (['rune', 'soul', 'relic', 'avalon'].includes(royalArtifactFilter.value)) {
      list = list.filter(e => e.is_artifact && e.artifact_tier === royalArtifactFilter.value);
    }

    if (state.royalProfitFilter.value !== 'all') {
      list = list.filter(e => getRoyalItemProfit(e) > 0);
    }

    const q = royalSearchQuery.value.trim().toLowerCase();
    if (q) {
      list = list.filter(e =>
        e.name.toLowerCase().includes(q) ||
        e.subcat.toLowerCase().includes(q) ||
        (e.artifact_name && e.artifact_name.toLowerCase().includes(q)) ||
        (e.royal_city_zh && e.royal_city_zh.toLowerCase().includes(q)) ||
        e.tier.includes(q)
      );
    }

    list = [...list].sort((a, b) => {
      const aStock = (a.royal_craftable_qty === undefined || a.royal_craftable_qty === null || a.royal_craftable_qty > 0) ? 1 : 0;
      const bStock = (b.royal_craftable_qty === undefined || b.royal_craftable_qty === null || b.royal_craftable_qty > 0) ? 1 : 0;
      if (aStock !== bStock) return bStock - aStock;

      if (royalSellChannel.value !== 'emv_discount' && (royalSortBy.value === 'royal_potential_desc' || royalSortBy.value === 'royal_safe_batch_desc')) {
        const aHasVol = (a.daily_avg_vol || 0) > 0 ? 1 : 0;
        const bHasVol = (b.daily_avg_vol || 0) > 0 ? 1 : 0;
        if (aHasVol !== bHasVol) return bHasVol - aHasVol;
      }

      if (royalSortBy.value === 'royal_safe_batch_desc') {
        return getRoyalBatchProfit(b) - getRoyalBatchProfit(a);
      } else if (royalSortBy.value === 'royal_batch_profit_desc') {
        return getRoyalCustomBatchProfit(b) - getRoyalCustomBatchProfit(a);
      } else if (royalSortBy.value === 'royal_potential_desc') {
        return getRoyalDailyPotential(b) - getRoyalDailyPotential(a);
      } else if (royalSortBy.value === 'royal_profit_desc') {
        return getRoyalItemProfit(b) - getRoyalItemProfit(a);
      } else if (royalSortBy.value === 'royal_roi_desc') {
        return parseFloat(getRoyalItemRoi(b)) - parseFloat(getRoyalItemRoi(a));
      } else if (royalSortBy.value === 'royal_focus_eff_desc') {
        return getRoyalSilverPerFocus(b) - getRoyalSilverPerFocus(a);
      }
      return getRoyalBatchProfit(b) - getRoyalBatchProfit(a);
    });

    return list;
  });

  const royalTotalPages = computed(() => Math.ceil(filteredRoyalEquipments.value.length / royalPageSize.value) || 1);

  const pagedRoyalEquipments = computed(() => {
    const start = (royalCurrentPage.value - 1) * royalPageSize.value;
    return filteredRoyalEquipments.value.slice(start, start + royalPageSize.value);
  });

  const goToRoyalPage = (targetPage) => {
    const maxP = royalTotalPages.value || 1;
    const clamped = Math.max(1, Math.min(maxP, parseInt(targetPage, 10) || 1));
    royalCurrentPage.value = clamped;
    royalPageInput.value = clamped;
    const el = document.getElementById('royal-table-top');
    if (el && typeof el.scrollIntoView === 'function') {
      el.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  };

  const royalEmptyDiagnostics = computed(() => {
    const q = royalSearchQuery.value.trim().toLowerCase();
    const matchedAll = q
      ? equipments.value.filter(e =>
          e.name.toLowerCase().includes(q) ||
          e.subcat.toLowerCase().includes(q) ||
          (e.royal_city_zh && e.royal_city_zh.toLowerCase().includes(q)) ||
          e.tier.includes(q)
        )
      : equipments.value;
    const feeFactor = 1.0 - (getRoyalEffectiveTaxPct() / 100.0);
    const calcProfit = (e, isFocus) => {
      const p = getRoyalEffectiveSellPrice(e);
      if (p <= 0) return -1;
      const cost = getRoyalItemCost(e, isFocus);
      if (cost <= 0) return -1;
      return Math.round(p * feeFactor - cost + getItemJournalSubsidy(e));
    };
    const isCraftOk = (e) => (e.royal_craftable_qty !== undefined ? e.royal_craftable_qty >= 1 : e.royal_is_depth_sufficient !== false);
    const isCurFocus = costMode.value === 'focus';
    const ifDisableCraftable = matchedAll.filter(e => state.royalProfitFilter.value === 'all' || calcProfit(e, isCurFocus) > 0).length;
    const ifSwitchFocus = matchedAll.filter(e => (!royalOnlyCraftable.value || isCraftOk(e)) && calcProfit(e, true) > 0).length;
    const blockers = [];
    if (royalOnlyCraftable.value && ifDisableCraftable > 0) blockers.push(`僅看現貨可造 (放寬後可得 ${ifDisableCraftable} 件)`);
    if (!isCurFocus && ifSwitchFocus > 0) blockers.push(`無專注模式 (切換「下專注」可得 ${ifSwitchFocus} 件)`);
    if (state.royalProfitFilter.value !== 'all' && matchedAll.length > 0 && ifDisableCraftable === 0) {
      blockers.push(`僅看可賺 (若含虧損共有 ${matchedAll.length} 件)`);
    }
    return {
      query: royalSearchQuery.value.trim(),
      totalMatchingSearch: matchedAll.length,
      ifDisableCraftable,
      ifSwitchFocus,
      blockers,
    };
  });

  const rescueRoyalClearSearch = () => { royalSearchQuery.value = ''; };
  const rescueRoyalDisableCraftable = () => { royalOnlyCraftable.value = false; };
  const rescueRoyalSwitchFocus = () => { costMode.value = 'focus'; };
  const rescueRoyalShowAll = () => {
    royalOnlyCraftable.value = false;
    state.royalProfitFilter.value = 'all';
    selectedRoyalCity.value = 'all';
  };

  return {
    toggleRoyalWorkshop,
    resetRoyalWorkshops,
    toggleRoyalMajorTier,
    resetRoyalMajorTiers,
    toggleRoyalEnchant,
    resetRoyalEnchants,
    countRoyalCraftableItems,
    countRoyalProfitableCraftable,
    getRoyalBaseEmv,
    getRoyalEmvSourceInfo,
    getRoyalEffectiveTaxPct,
    getRoyalEffectiveSellPrice,
    startEditEmv,
    cancelEditEmv,
    saveCustomEmv,
    getRoyalSafeBatchInfo,
    getRoyalSafeBatchQty,
    canAddRoyalBatch,
    getRoyalItemCost,
    getRoyalItemProfit,
    getRoyalItemRoi,
    getRoyalExtraProfit,
    getRoyalCostSavingPct,
    getRoyalProfitBoostPct,
    getRoyalDailyPotential,
    getRoyalCustomBatchProfit,
    getRoyalDigestionDays,
    getRoyalDigestionClass,
    getRoyalBatchProfit,
    getRoyalRealisticPotential,
    getRoyalSilverPerFocus,
    getRoyalQualityProfit,
    countRoyalNoFocus,
    countRoyalFocus,
    countRoyalFocusTotal,
    profitableRoyalCount,
    activeRoyalFilterTags,
    royalAvgExtraProfit,
    royalAvgCostSavingPct,
    maxRoyalPotentialItem,
    filteredRoyalEquipments,
    royalEmptyDiagnostics,
    rescueRoyalClearSearch,
    rescueRoyalDisableCraftable,
    rescueRoyalSwitchFocus,
    rescueRoyalShowAll,
    royalTotalPages,
    pagedRoyalEquipments,
    goToRoyalPage,
  };
}
