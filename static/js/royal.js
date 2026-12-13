// 皇家城市製造分頁狀態、選品排序與量化指標
import { getRoyalItemCost } from './utils.js?v=20261213b';

export function useRoyal(state, radar) {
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
    royalOnlyCraftable,
    royalCurrentPage,
    royalPageSize,
    royalPageInput,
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

  const getRoyalSafeBatchQty = (item) => {
    if (!item) return 0;
    if (item.royal_craftable_qty !== undefined && item.royal_craftable_qty !== null && Number(item.royal_craftable_qty) <= 0) {
      return 0;
    }
    if (item.royal_safe_batch_qty !== undefined && item.royal_safe_batch_qty !== null) {
      return Number(item.royal_safe_batch_qty);
    }
    const base = getSafeBatchQty(item);
    if (item.royal_craftable_qty > 0) {
      return Math.min(base, Math.floor(item.royal_craftable_qty));
    }
    return base;
  };

  const getRoyalItemProfit = (item) => {
    const p = getItemPrice(item);
    if (p <= 0) return 0;
    const cost = getRoyalItemCost(item, costMode.value === 'focus');
    if (cost <= 0) return 0;
    const feeFactor = 1.0 - (effectiveTaxPct.value / 100.0);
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
    return equipments.value.filter(e => {
      const p = getItemPrice(e);
      if (p <= 0) return false;
      const cost = getRoyalItemCost(e, false);
      if (cost <= 0) return false;
      const feeFactor = 1.0 - (effectiveTaxPct.value / 100.0);
      const subsidy = getItemJournalSubsidy(e);
      return Math.round(p * feeFactor - cost + subsidy) > 0;
    }).length;
  });

  const countRoyalFocus = computed(() => {
    return equipments.value.filter(e => {
      const p = getItemPrice(e);
      if (p <= 0) return false;
      const costNoFocus = getRoyalItemCost(e, false);
      const costFocus = getRoyalItemCost(e, true);
      if (costFocus <= 0) return false;
      const feeFactor = 1.0 - (effectiveTaxPct.value / 100.0);
      const subsidy = getItemJournalSubsidy(e);
      const profitNoFocus = Math.round(p * feeFactor - costNoFocus + subsidy);
      const profitFocus = Math.round(p * feeFactor - costFocus + subsidy);
      return profitNoFocus <= 0 && profitFocus > 0;
    }).length;
  });

  const countRoyalFocusTotal = computed(() => {
    return equipments.value.filter(e => {
      const p = getItemPrice(e);
      if (p <= 0) return false;
      const costFocus = getRoyalItemCost(e, true);
      if (costFocus <= 0) return false;
      const feeFactor = 1.0 - (effectiveTaxPct.value / 100.0);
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
    tags.push(royalOnlyCraftable.value ? '僅看產地現貨可造' : '含產地缺料裝備');
    tags.push(costMode.value === 'focus' ? '下專注' : '無專注');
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

    list = list.filter(e => getRoyalItemProfit(e) > 0);

    const q = royalSearchQuery.value.trim().toLowerCase();
    if (q) {
      list = list.filter(e =>
        e.name.toLowerCase().includes(q) ||
        e.subcat.toLowerCase().includes(q) ||
        (e.royal_city_zh && e.royal_city_zh.toLowerCase().includes(q)) ||
        e.tier.includes(q)
      );
    }

    list = [...list].sort((a, b) => {
      const aStock = (a.royal_craftable_qty === undefined || a.royal_craftable_qty === null || a.royal_craftable_qty > 0) ? 1 : 0;
      const bStock = (b.royal_craftable_qty === undefined || b.royal_craftable_qty === null || b.royal_craftable_qty > 0) ? 1 : 0;
      if (aStock !== bStock) return bStock - aStock;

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

  return {
    toggleRoyalWorkshop,
    resetRoyalWorkshops,
    toggleRoyalMajorTier,
    resetRoyalMajorTiers,
    toggleRoyalEnchant,
    resetRoyalEnchants,
    countRoyalCraftableItems,
    countRoyalProfitableCraftable,
    getRoyalSafeBatchQty,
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
    royalTotalPages,
    pagedRoyalEquipments,
    goToRoyalPage,
  };
}
