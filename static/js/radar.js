// 黑市雷達、跨城材料行情與全身設定業務邏輯
import {
  apiGetRadar,
  apiTriggerScan,
  apiSaveConfig,
  apiRefreshMaterials,
  apiSaveManualMaterialPrice,
  apiRefreshArtifacts,
  apiSaveManualArtifactPrice,
} from './api.js?v=20261220b';
import {
  formatMaterialAge,
  formatNumber,
  matchItemCategory,
  getRoyalItemCost,
  safeParseJSON,
  computeSafeBatchBreakdown,
} from './utils.js?v=20261220b';

export function useRadar(state, specs) {
  const { computed } = window.Vue;
  const {
    equipments,
    materials,
    artifacts,
    enchantMats,
    refiningItems,
    refiningResources,
    savedMaterialsCache,
    isRefreshingMaterials,
    materialsRefreshMsg,
    isRefreshingArtifacts,
    artifactsRefreshMsg,
    priceCheckerTab,
    priceCheckerSearch,
    priceCheckerTier,
    priceCheckerArtTier,
    priceCheckerWorkshop,
    priceCheckerPage,
    editingArtKey,
    editingArtPrice,
    isSavingManualArt,
    isLoadingRadar,
    isScanning,
    scanProgressMsg,
    lastScanTime,
    serverKey,
    editingMatKey,
    editingMatPrice,
    isSavingManualMat,
    selectedWorkshop,
    selectedTier,
    selectedMajorTier,
    selectedEnchant,
    artifactFilter,
    selectedWorkshops,
    selectedMajorTiers,
    selectedEnchants,
    runePrices,
    customRunePrices,
    searchQuery,
    profitFilter,
    sortBy,
    isVolumeOnly,
    royalProfitFilter,
    royalSortBy,
    sellMode,
    instantTaxPct,
    orderFeePct,
    journalSubsidyMode,
    safeBatchPct,
    safeBatchCap,
    royalBatchQty,
    bubbleThreshold,
    qualityBenchmark,
    costMode,
    dailyBonus1,
    dailyBonus2,
    onlyDailyBonus,
    enableStationFee,
    stationFeeRate,
    onlyCraftable,
    activeStageFilter,
    expandedIds,
    currentPage,
    pageSize,
    radarPageInput,
    showSettingsModal,
    showGlossaryModal,
    activeGlossaryKey,
    settingsForm,
    equipmentDefinitions,
    copyTextWithFeedback,
  } = state;

  const materialsFreshCount = computed(() => {
    return materials.value.filter(m => {
      const hasRef = (m.refining_price || 0) > 0;
      const hasCaer = (m.caerleon_price || 0) > 0 && (m.sell_min || m.caerleon_price || 0) > 0;
      if (!hasRef || !hasCaer) return false;
      const refAge = formatMaterialAge(m.refining_updated_at);
      const caerAge = formatMaterialAge(m.caerleon_updated_at);
      const refOk = refAge.level === 'fresh' || refAge.level === 'recent';
      const caerOk = caerAge.level === 'fresh' || caerAge.level === 'recent';
      return refOk && caerOk;
    }).length;
  });

  const materialsRefiningFreshCount = computed(() => {
    return materials.value.filter(m => {
      if (!((m.refining_price || 0) > 0)) return false;
      const age = formatMaterialAge(m.refining_updated_at);
      return age.level === 'fresh' || age.level === 'recent';
    }).length;
  });

  const materialsMissingCaerleonCount = computed(() => {
    return materials.value.filter(m => !(m.caerleon_price > 0) || !(m.sell_min || m.caerleon_price || 0)).length;
  });

  const materialsMissingRefiningCount = computed(() => {
    return materials.value.filter(m => !(m.refining_price > 0)).length;
  });

  const materialsMissingQuoteCount = computed(() => {
    return materials.value.filter(m => {
      const missingRef = !(m.refining_price > 0);
      const missingCaer = !(m.caerleon_price > 0) || !(m.sell_min || m.caerleon_price || 0);
      return missingRef || missingCaer;
    }).length;
  });

  const materialsStaleCount = computed(() => {
    return materials.value.filter(m => {
      const hasRef = (m.refining_price || 0) > 0;
      const hasCaer = (m.caerleon_price || 0) > 0 && (m.sell_min || m.caerleon_price || 0) > 0;
      const refAge = formatMaterialAge(m.refining_updated_at);
      const caerAge = formatMaterialAge(m.caerleon_updated_at);
      const refExp = hasRef && refAge.level === 'expired';
      const caerExp = hasCaer && caerAge.level === 'expired';
      if (refExp || caerExp) return false;
      return (hasRef && refAge.level === 'stale') || (hasCaer && caerAge.level === 'stale');
    }).length;
  });

  const materialsExpiredCount = computed(() => {
    return materials.value.filter(m => {
      const hasRef = (m.refining_price || 0) > 0;
      const hasCaer = (m.caerleon_price || 0) > 0 && (m.sell_min || m.caerleon_price || 0) > 0;
      const refAge = formatMaterialAge(m.refining_updated_at);
      const caerAge = formatMaterialAge(m.caerleon_updated_at);
      return (hasRef && refAge.level === 'expired') || (hasCaer && caerAge.level === 'expired');
    }).length;
  });

  const getEffectiveRunePrice = (tierKey) => {
    const tKey = String(tierKey).startsWith('T') ? tierKey : ('T' + tierKey);
    if (customRunePrices.value && customRunePrices.value[tKey] !== null && customRunePrices.value[tKey] !== undefined && customRunePrices.value[tKey] > 0) {
      return Number(customRunePrices.value[tKey]);
    }
    return runePrices.value[tKey]?.effective_price || (tKey === 'T4' ? 14 : (tKey === 'T5' ? 50 : (tKey === 'T6' ? 320 : (tKey === 'T7' ? 1500 : 6000))));
  };

  const recomputeItemRuneEnchant = (item) => {
    if (!item || !item.rune_enchant || !item.rune_enchant.applicable) return;
    const runeTier = item.rune_enchant.rune_tier || ('T' + item.tier.split('.')[0]);
    const runePrice = getEffectiveRunePrice(runeTier);
    const totalRuneCost = item.rune_enchant.rune_count * runePrice;
    item.rune_enchant.rune_price = runePrice;
    item.rune_enchant.total_rune_cost = totalRuneCost;

    if (item.rune_enchant.flat_cost_no_focus !== undefined) {
      const enchantCostNf = item.rune_enchant.flat_cost_no_focus + totalRuneCost;
      const enchantCostF = item.rune_enchant.flat_cost_focus + totalRuneCost;
      const directCostNf = item.rune_enchant.direct_cost_no_focus;
      item.rune_enchant.enchant_cost_no_focus = enchantCostNf;
      item.rune_enchant.enchant_cost_focus = enchantCostF;
      item.rune_enchant.is_cheaper = directCostNf > 0 && enchantCostNf < directCostNf;
      item.rune_enchant.saved_silver = item.rune_enchant.is_cheaper ? (directCostNf - enchantCostNf) : 0;
    }

    if (item.rune_enchant.royal_flat_cost_no_focus !== undefined) {
      const royalEnchantNf = item.rune_enchant.royal_flat_cost_no_focus + totalRuneCost;
      const royalEnchantF = item.rune_enchant.royal_flat_cost_focus + totalRuneCost;
      const royalDirectNf = item.rune_enchant.royal_direct_cost_no_focus;
      item.rune_enchant.royal_enchant_cost_no_focus = royalEnchantNf;
      item.rune_enchant.royal_enchant_cost_focus = royalEnchantF;
      item.rune_enchant.royal_is_cheaper = royalDirectNf > 0 && royalEnchantNf < royalDirectNf;
      item.rune_enchant.royal_saved_silver = item.rune_enchant.royal_is_cheaper ? (royalDirectNf - royalEnchantNf) : 0;
    }
  };

  const recomputeItemRoyalDepth = (item) => {
    if (!item || !item.recipe) return;
    if (item.royal_craftable_qty !== undefined && item.royal_craftable_qty > 0) return;
    if (!materials.value || materials.value.length === 0) return;

    let maxCraft = 999999;
    let hasMat = false;
    for (const [matType, count] of Object.entries(item.recipe)) {
      const mInfo = materials.value.find(m => m.mat_type === matType && m.tier === item.tier);
      if (!mInfo) continue;
      hasMat = true;
      const avail = mInfo.refining_available_qty || 0;
      if (avail < count) {
        maxCraft = 0;
        break;
      }
      maxCraft = Math.min(maxCraft, Math.floor(avail / count));
    }
    if (hasMat && maxCraft !== 999999) {
      item.royal_craftable_qty = maxCraft;
      item.royal_is_depth_sufficient = maxCraft >= 1;
    }
  };

  const loadRadarData = async () => {
    try {
      const res = await apiGetRadar();
      const data = await res.json();
      equipments.value = data.equipments || [];
      if (data.materials && data.materials.length > 0) {
        materials.value = data.materials;
        localStorage.setItem('albion_materials_cache', JSON.stringify(data.materials));
      } else if (savedMaterialsCache && (!materials.value || materials.value.length === 0)) {
        materials.value = safeParseJSON(savedMaterialsCache, []);
      }
      if (data.artifacts && data.artifacts.length > 0) {
        artifacts.value = data.artifacts;
        try {
          localStorage.setItem('albion_artifacts_cache', JSON.stringify(data.artifacts));
        } catch (e) {}
      }
      if (data.enchant_mats && data.enchant_mats.length > 0) {
        enchantMats.value = data.enchant_mats;
      }
      if (data.refining && data.refining.length > 0) {
        refiningItems.value = data.refining;
      }
      if (data.refining_resources && data.refining_resources.length > 0) {
        refiningResources.value = data.refining_resources;
      }
      if (data.equipment_definitions && data.equipment_definitions.length > 0) {
        equipmentDefinitions.value = data.equipment_definitions;
      }
      lastScanTime.value = data.last_scan_time;
      serverKey.value = data.server || 'east';
      if (data.rune_prices) {
        runePrices.value = data.rune_prices;
      }
      if (data.custom_rune_prices && !localStorage.getItem('albion_custom_rune_prices')) {
        customRunePrices.value = data.custom_rune_prices;
      }
      equipments.value.forEach(eq => {
        recomputeItemRuneEnchant(eq);
        recomputeItemRoyalDepth(eq);
      });
    } catch (e) {
      console.error(e);
    } finally {
      isLoadingRadar.value = false;
    }
  };

  const refreshMaterials = async () => {
    if (isRefreshingMaterials.value || isScanning.value) return;
    isRefreshingMaterials.value = true;
    materialsRefreshMsg.value = '正在主動抓取各城材料最新報價與盤口...';
    try {
      const res = await apiRefreshMaterials();
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      if (data.success && data.materials) {
        materials.value = data.materials;
        localStorage.setItem('albion_materials_cache', JSON.stringify(data.materials));
        copyTextWithFeedback(`跨城材料行情更新成功 (${data.count} 款材料，耗時 ${data.elapsed.toFixed(1)} 秒)`, '材料行情已同步儲存');
        materialsRefreshMsg.value = `更新成功 (耗時 ${data.elapsed.toFixed(1)}s)`;
        if (equipments.value.length > 0) {
          await loadRadarData();
        }
      } else {
        materialsRefreshMsg.value = data.error || '更新失敗';
      }
    } catch (e) {
      console.error('主動更新跨城材料失敗:', e);
      materialsRefreshMsg.value = '連線失敗，請檢查網路';
    } finally {
      isRefreshingMaterials.value = false;
      setTimeout(() => { materialsRefreshMsg.value = ''; }, 4000);
    }
  };

  const startEditMaterialPrice = (m, cityScope = 'refining') => {
    editingMatKey.value = `${m.mat_type}_${m.tier}_${cityScope}`;
    editingMatPrice.value = cityScope === 'refining'
      ? (m.refining_price || 0)
      : (m.caerleon_price || m.sell_min || 0);
  };

  const cancelEditMaterialPrice = () => {
    editingMatKey.value = null;
    editingMatPrice.value = null;
  };

  const saveManualMaterialPrice = async (m, cityScope = 'refining', resetToApi = false) => {
    if (isSavingManualMat.value) return;
    const priceVal = resetToApi ? 0 : parseInt(editingMatPrice.value, 10);
    if (!resetToApi && (isNaN(priceVal) || priceVal <= 0)) {
      alert('請輸入大於 0 的有效價格！');
      return;
    }
    isSavingManualMat.value = true;
    try {
      const res = await apiSaveManualMaterialPrice({
        mat_type: m.mat_type,
        tier: m.tier,
        city_scope: cityScope,
        price: priceVal,
      });
      if (!res.ok) {
        const errText = await res.text();
        throw new Error(`HTTP ${res.status}: ${errText}`);
      }
      const data = await res.json();
      if (data.success && data.materials) {
        materials.value = data.materials;
        localStorage.setItem('albion_materials_cache', JSON.stringify(data.materials));
        cancelEditMaterialPrice();
        if (resetToApi) {
          copyTextWithFeedback(`已重設 T${m.tier} ${m.mat_name} 手動鎖定`, '重抓取 API');
          isSavingManualMat.value = false;
          await refreshMaterials();
          return;
        }
        copyTextWithFeedback(
          `T${m.tier} ${m.mat_name} 已更新為 ${formatNumber(priceVal)} 銀`,
          '手動價格已保存'
        );
        if (equipments.value.length > 0) {
          await loadRadarData();
        }
      }
    } catch (e) {
      console.error('儲存手動材料價格失敗:', e);
      alert('儲存手動材料價格失敗: ' + (e.message || e));
    } finally {
      isSavingManualMat.value = false;
    }
  };

  const toggleWorkshop = (val) => {
    const idx = selectedWorkshops.value.indexOf(val);
    if (idx > -1) selectedWorkshops.value.splice(idx, 1);
    else selectedWorkshops.value.push(val);
  };
  const resetWorkshops = () => { selectedWorkshops.value = []; };

  const toggleMajorTier = (val) => {
    const idx = selectedMajorTiers.value.indexOf(val);
    if (idx > -1) selectedMajorTiers.value.splice(idx, 1);
    else selectedMajorTiers.value.push(val);
  };
  const resetMajorTiers = () => { selectedMajorTiers.value = []; };

  const toggleEnchant = (val) => {
    const idx = selectedEnchants.value.indexOf(val);
    if (idx > -1) selectedEnchants.value.splice(idx, 1);
    else selectedEnchants.value.push(val);
  };
  const resetEnchants = () => { selectedEnchants.value = []; };

  const saveCustomRunePrices = () => {
    localStorage.setItem('albion_custom_rune_prices', JSON.stringify(customRunePrices.value));
    equipments.value.forEach(recomputeItemRuneEnchant);
    specs.saveSpecsToFile(false);
  };

  const resetRunePrices = () => {
    customRunePrices.value = { T4: null, T5: null, T6: null, T7: null, T8: null };
    localStorage.removeItem('albion_custom_rune_prices');
    equipments.value.forEach(recomputeItemRuneEnchant);
    specs.saveSpecsToFile(false);
  };

  const toggleVolumeOnly = () => {
    isVolumeOnly.value = !isVolumeOnly.value;
    if (isVolumeOnly.value) {
      profitFilter.value = 'profitable';
      royalProfitFilter.value = 'profitable';
      sortBy.value = 'batch_profit_desc';
      royalSortBy.value = 'royal_batch_profit_desc';
    }
  };

  const effectiveTaxPct = computed(() => {
    if (sellMode.value === 'order') {
      return (instantTaxPct.value || 4.0) + (orderFeePct.value || 2.5);
    }
    return (instantTaxPct.value || 4.0);
  });

  const setSellMode = (mode) => {
    sellMode.value = mode;
    localStorage.setItem('albion_sell_mode', mode);
  };

  const journalSubsidyLabel = computed(() => {
    if (journalSubsidyMode.value === 'laborer') return '🏝️ 島嶼工人產出 (木/皮/鐵/布)';
    if (journalSubsidyMode.value === 'sell') return '💰 日誌市場直售 (現金折抵)';
    return '❌ 不計日誌補貼';
  });

  const getItemBonusInfo = (item) => {
    let b1 = 0;
    let b2 = 0;
    if (dailyBonus1.value.enabled && matchItemCategory(item, dailyBonus1.value.cat)) {
      b1 = (parseFloat(dailyBonus1.value.rate) || 0) / 100.0;
    }
    if (dailyBonus2.value.enabled && matchItemCategory(item, dailyBonus2.value.cat)) {
      b2 = (parseFloat(dailyBonus2.value.rate) || 0) / 100.0;
    }
    const effRate = Math.max(b1, b2);
    return {
      hasBonus: effRate > 0,
      effRate,
      isSlot1: b1 > 0,
      isSlot2: b2 > 0,
      b1Pct: Math.round(b1 * 100),
      b2Pct: Math.round(b2 * 100),
    };
  };

  const isItemInDailyBonus = (item) => getItemBonusInfo(item).hasBonus;

  const getItemRrr = (item, isFocus) => {
    const baseRrr = isFocus
      ? ((settingsForm.value.rrrFocusPct || 47.9) / 100)
      : ((settingsForm.value.rrrNoFocusPct || 15.2) / 100);
    const info = getItemBonusInfo(item);
    if (!info.hasBonus) return baseRrr;
    const B = baseRrr / (1.0 - baseRrr);
    const BNew = B + info.effRate;
    return BNew / (1.0 + BNew);
  };

  const calcBonusRrr = (ratePct, isFocus) => {
    const baseRrr = isFocus
      ? ((settingsForm.value.rrrFocusPct || 47.9) / 100)
      : ((settingsForm.value.rrrNoFocusPct || 15.2) / 100);
    const r = (parseFloat(ratePct) || 0) / 100.0;
    if (r <= 0) return baseRrr;
    const B = baseRrr / (1.0 - baseRrr);
    const BNew = B + r;
    return BNew / (1.0 + BNew);
  };

  const dailyBonusItemCount = computed(() => {
    if (!dailyBonus1.value.enabled && !dailyBonus2.value.enabled) return 0;
    return equipments.value.filter(e => isItemInDailyBonus(e)).length;
  });

  const getItemStationFee = (item) => {
    if (!enableStationFee.value) return 0;
    const feeRate = parseFloat(stationFeeRate.value) || 0;
    if (feeRate <= 0) return 0;

    const parts = item.tier.split('.');
    const t = parseInt(parts[0], 10);
    const e = parseInt(parts[1] || '0', 10);
    const matIv = Math.pow(2, (t - 1 + e));

    let totalIv = 0;
    if (item.recipe && Object.keys(item.recipe).length > 0) {
      for (const count of Object.values(item.recipe)) {
        totalIv += count * matIv;
      }
    } else {
      totalIv = 20 * matIv;
    }

    return Math.round(totalIv * 0.1125 * (feeRate / 100.0));
  };

  const getItemCost = (item, isFocus, forceRune = null) => {
    if (!item) return 0;
    const isArt = !!item.is_artifact;
    const artCost = isArt ? (item.artifact_caerleon_price || 0) : 0;
    if (isArt && artCost <= 0) return 0;
    const useRune = (forceRune !== null && forceRune !== undefined)
      ? !!(forceRune && item.rune_enchant && item.rune_enchant.applicable)
      : !!(item.rune_enchant && item.rune_enchant.is_cheaper);
    if (useRune) {
      const c = isFocus ? item.rune_enchant.enchant_cost_focus : item.rune_enchant.enchant_cost_no_focus;
      if (c > 0) return c;
    }
    if (!item.raw_cost || item.raw_cost <= 0) return 0;
    const rrr = getItemRrr(item, isFocus);
    return Math.round(item.raw_cost * (1.0 - rrr)) + artCost;
  };

  const serverNameText = computed(() => {
    if (serverKey.value === 'east') return '亞洲服 (East)';
    if (serverKey.value === 'west') return '美洲服 (West)';
    return '歐洲服 (Europe)';
  });

  const benchmarkLabel = computed(() => {
    if (qualityBenchmark.value === 'compat_max') return '向下相容最高';
    if (qualityBenchmark.value === 'expected') return '批量期望售價';
    if (qualityBenchmark.value === 'history_7d') return '7天黑市均價';
    if (qualityBenchmark.value === 'common_max') return '一般/優良最高';
    if (qualityBenchmark.value === 'common_avg') return '一般/優良均價';
    if (qualityBenchmark.value === 'normal') return '一般 Q1';
    if (qualityBenchmark.value === 'good') return '優良 Q2';
    return 'Q1~Q3均價';
  });

  const getItemPrice = (item) => {
    if (!item) return 0;
    if (qualityBenchmark.value === 'compat_max') {
      const p = item.compat_max_price || item.common_max_price || 0;
      if (p <= 0 && (item.common_7d_avg > 0 || item.avg_price_7d > 0)) {
        return item.common_7d_avg || item.avg_price_7d;
      }
      return p;
    }
    if (qualityBenchmark.value === 'compat_safe') {
      if ((item.bubble_risk === 'high_risk' || !item.compat_max_price) && (item.common_7d_avg > 0 || item.avg_price_7d > 0)) {
        return item.common_7d_avg || item.avg_price_7d;
      }
      return item.compat_max_price || item.common_max_price || item.common_7d_avg || 0;
    }
    if (qualityBenchmark.value === 'history_7d') {
      return item.common_7d_avg || item.avg_price_7d || item.compat_max_price || 0;
    }
    if (qualityBenchmark.value === 'expected') {
      const odds = specs.getItemCraftingOdds(item);
      let effQ1 = item.eff_normal || item.p_normal || 0;
      let effQ2 = item.eff_good || Math.max(effQ1, item.p_good || 0);
      let effQ3 = item.eff_outstanding || Math.max(effQ2, item.p_outstanding || 0);
      let effQ4 = item.eff_excellent || Math.max(effQ3, item.p_excellent || 0);
      let effQ5 = item.eff_masterpiece || Math.max(effQ4, item.p_masterpiece || 0);
      if (effQ1 <= 0 && item.common_7d_avg > 0) {
        effQ1 = item.common_7d_avg;
        effQ2 = Math.max(effQ2, effQ1);
        effQ3 = Math.max(effQ3, effQ2);
        effQ4 = Math.max(effQ4, effQ3);
        effQ5 = Math.max(effQ5, effQ4);
      }
      const exp = Math.round(
        effQ1 * odds.q1 +
        effQ2 * odds.q2 +
        effQ3 * odds.q3 +
        effQ4 * odds.q4 +
        effQ5 * odds.q5
      );
      return exp > 0 ? exp : (item.compat_max_price || item.common_7d_avg || 0);
    }
    if (qualityBenchmark.value === 'common_max') return item.common_max_price || item.common_7d_avg || 0;
    if (qualityBenchmark.value === 'common_avg') return item.common_avg_price || item.common_7d_avg || 0;
    if (qualityBenchmark.value === 'normal') return item.eff_normal || item.p_normal || item.common_7d_avg || 0;
    if (qualityBenchmark.value === 'good') return item.eff_good || item.p_good || item.common_7d_avg || 0;
    return item.top3_avg_price || item.common_7d_avg || 0;
  };

  const isItemPriceFromHistory = (item) => {
    if (!item) return false;
    if (qualityBenchmark.value === 'history_7d') return true;
    if (qualityBenchmark.value === 'compat_safe' && item.bubble_risk === 'high_risk') return true;
    const instant = item.compat_max_price || item.common_max_price || 0;
    return instant <= 0 && (item.common_7d_avg > 0 || item.avg_price_7d > 0);
  };

  const getItemJournalSubsidy = (item) => {
    if (journalSubsidyMode.value === 'off' || !item.journal) return 0;
    return item.journal.market_subsidy || 0;
  };

  const getItemProfit = (item) => {
    const p = getItemPrice(item);
    if (p <= 0) return 0;
    const cost = getItemCost(item, costMode.value === 'focus');
    if (cost <= 0) return 0;
    const feeFactor = 1.0 - (effectiveTaxPct.value / 100.0);
    const stationFee = getItemStationFee(item);
    const subsidy = getItemJournalSubsidy(item);
    return Math.round(p * feeFactor - cost - stationFee + subsidy);
  };

  const getItemRoi = (item) => {
    const cost = getItemCost(item, costMode.value === 'focus');
    const profit = getItemProfit(item);
    if (cost <= 0) return 0.0;
    return (profit / cost * 100).toFixed(1);
  };

  const getItemDailyPotential = (item) => {
    const profit = getItemProfit(item);
    const dailyVol = item.daily_avg_vol || 0;
    if (profit <= 0 || dailyVol <= 0) return 0;
    return Math.round(profit * dailyVol);
  };

  const getWeeklyAvgProfit = (item, isRoyal = false) => {
    if (!item) return 0;
    const avg = item.common_7d_avg || item.avg_price_7d || 0;
    if (avg <= 0) return 0;
    const cost = isRoyal
      ? getRoyalItemCost(item, costMode.value === 'focus')
      : getItemCost(item, costMode.value === 'focus');
    if (cost <= 0) return 0;
    const feeFactor = 1.0 - (effectiveTaxPct.value / 100.0);
    const stationFee = isRoyal ? 0 : getItemStationFee(item);
    const subsidy = getItemJournalSubsidy(item);
    return Math.round(avg * feeFactor - cost - stationFee + subsidy);
  };

  const getSafeBatchInfo = (item) => {
    if (!item) {
      return { qty: 0, baseQty: 0, capitalCap: 0, craftableCap: 0, limitReason: '', formulaText: '' };
    }
    return computeSafeBatchBreakdown({
      dailyVol: item.daily_avg_vol || 0,
      unitCost: getItemCost(item, costMode.value === 'focus'),
      unitProfit: getItemProfit(item),
      craftableQty: item.craftable_qty,
      bubbleRisk: item.bubble_risk || 'stable',
      safeBatchPct: safeBatchPct.value || 0.15,
      safeBatchCap: safeBatchCap.value,
    });
  };

  const getSafeBatchQty = (item) => getSafeBatchInfo(item).qty;

  const canAddRadarBatch = (item) => getItemProfit(item) > 0 && getSafeBatchQty(item) > 0;

  const getBatchProfit = (item) => {
    const profit = getItemProfit(item);
    const qty = getSafeBatchQty(item);
    if (profit <= 0 || qty <= 0) return 0;
    return Math.round(profit * qty);
  };

  const getItemSilverPerFocus = (item) => {
    const fCost = specs.getItemFocusCost(item);
    if (!fCost || fCost <= 0) return 0.0;
    const costNoFocus = getItemCost(item, false);
    const costFocus = getItemCost(item, true);
    const profitDiff = costNoFocus - costFocus;
    if (profitDiff <= 0) return 0.0;
    return parseFloat((profitDiff / fCost).toFixed(1));
  };

  const getRealisticDailyPotential = (item) => getBatchProfit(item) * 2;

  const getQualityProfit = (item, q, isFocus, mode = 'benchmark') => {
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
    const cost = getItemCost(item, isFocus);
    if (cost <= 0) return 0;
    const feeFactor = 1.0 - (effectiveTaxPct.value / 100.0);
    const stationFee = getItemStationFee(item);
    const subsidy = getItemJournalSubsidy(item);
    return Math.round(price * feeFactor - cost - stationFee + subsidy);
  };

  const countProfitableNoFocus = computed(() => {
    const feeFactor = 1.0 - (effectiveTaxPct.value / 100.0);
    return equipments.value.filter(e => {
      const p = getItemPrice(e);
      const cost = getItemCost(e, false);
      const stationFee = getItemStationFee(e);
      const subsidy = getItemJournalSubsidy(e);
      return p > 0 && cost > 0 && (p * feeFactor - cost - stationFee + subsidy) > 0;
    }).length;
  });

  const countProfitableFocus = computed(() => {
    const feeFactor = 1.0 - (effectiveTaxPct.value / 100.0);
    return equipments.value.filter(e => {
      const p = getItemPrice(e);
      const cost = getItemCost(e, true);
      const stationFee = getItemStationFee(e);
      const subsidy = getItemJournalSubsidy(e);
      return p > 0 && cost > 0 && (p * feeFactor - cost - stationFee + subsidy) > 0;
    }).length;
  });

  const countProfitableFocusOnly = computed(() => {
    const feeFactor = 1.0 - (effectiveTaxPct.value / 100.0);
    return equipments.value.filter(e => {
      const p = getItemPrice(e);
      if (p <= 0) return false;
      const stationFee = getItemStationFee(e);
      const subsidy = getItemJournalSubsidy(e);
      const cNf = getItemCost(e, false);
      const cF = getItemCost(e, true);
      const pNf = cNf > 0 ? (p * feeFactor - cNf - stationFee + subsidy) : 0;
      const pF = cF > 0 ? (p * feeFactor - cF - stationFee + subsidy) : 0;
      return pNf <= 0 && pF > 0;
    }).length;
  });

  const countProfitableCraftable = computed(() => {
    return equipments.value.filter(e => {
      const craftOk = (e.craftable_qty !== undefined ? e.craftable_qty >= 1 : e.is_depth_sufficient !== false);
      return craftOk && getItemProfit(e) > 0;
    }).length;
  });

  const activeRadarFilterTags = computed(() => {
    const tags = [];
    tags.push(onlyCraftable.value ? '僅看現貨可造' : '含缺料裝備');
    tags.push(profitFilter.value === 'all' ? '含虧損・無單品項' : '僅看可賺');
    tags.push(costMode.value === 'focus' ? '計算模式：下專注' : '計算模式：無專注');
    tags.push(sellMode.value === 'order' ? '掛單出貨' : '即時砸單');
    if (selectedWorkshops.value && selectedWorkshops.value.length > 0) {
      tags.push(`工坊:${selectedWorkshops.value.join('+')}`);
    }
    if (selectedMajorTiers.value && selectedMajorTiers.value.length > 0) {
      tags.push(`階級:T${selectedMajorTiers.value.join('/T')}`);
    }
    if (selectedEnchants.value && selectedEnchants.value.length > 0) {
      tags.push(`附魔:.${selectedEnchants.value.join('/.')}`);
    }
    if (artifactFilter.value !== 'all') {
      const artMap = { non_artifact: '僅無神器', artifact: '全部神器', rune: '符文神器', soul: '魂石神器', relic: '遺跡神器', avalon: '阿瓦隆神器' };
      tags.push(`神器:${artMap[artifactFilter.value] || artifactFilter.value}`);
    }
    if (isVolumeOnly.value) tags.push('高流動跑量');
    if (onlyDailyBonus.value) tags.push('僅限今日加成');
    if (searchQuery.value.trim()) tags.push(`關鍵字:${searchQuery.value.trim()}`);
    return tags;
  });

  const maxProfitItem = computed(() => {
    let maxVal = 0;
    let bestName = '';
    equipments.value.forEach(e => {
      const profit = getItemProfit(e);
      if (profit > maxVal) {
        maxVal = profit;
        bestName = e.name;
      }
    });
    return { profit: maxVal, name: bestName };
  });

  const maxPotentialItem = computed(() => {
    let maxVal = 0;
    let bestName = '';
    let bestVol = 0;
    equipments.value.forEach(e => {
      const pot = getItemDailyPotential(e);
      if (pot > maxVal) {
        maxVal = pot;
        bestName = e.name;
        bestVol = e.daily_avg_vol || 0;
      }
    });
    return { potential: maxVal, name: bestName, vol: bestVol };
  });

  const filteredEquipments = computed(() => {
    let list = equipments.value;

    if (onlyCraftable.value) {
      list = list.filter(e => {
        if (e.craftable_qty !== undefined) {
          return e.craftable_qty >= 1;
        }
        return e.is_depth_sufficient !== false;
      });
    }

    if (isVolumeOnly.value) {
      const vTiers = ['4.0', '4.1', '5.0', '5.1'];
      list = list.filter(e => vTiers.includes(e.tier) && (e.daily_avg_vol || 0) >= 20 && getItemProfit(e) > 0);
    }

    if (activeStageFilter.value === 1) {
      const s1Tiers = ['4.0', '4.1', '4.2', '5.0'];
      list = list.filter(e => s1Tiers.includes(e.tier) && (e.daily_avg_vol || 0) >= 15 && e.bubble_risk !== 'high_risk');
    } else if (activeStageFilter.value === 2) {
      const s2Tiers = ['5.0', '5.1', '5.2', '6.0'];
      list = list.filter(e => (e.cat === '獵人' || s2Tiers.includes(e.tier)) && (e.daily_avg_vol || 0) >= 10 && e.bubble_risk !== 'high_risk');
    } else if (activeStageFilter.value === 3) {
      const s3Tiers = ['6.0', '6.1', '6.2'];
      list = list.filter(e => s3Tiers.includes(e.tier) && (e.daily_avg_vol || 0) >= 8 && e.bubble_risk !== 'high_risk');
    } else if (activeStageFilter.value === 4) {
      list = list.filter(e => (e.daily_avg_vol || 0) >= 5 && e.bubble_risk !== 'high_risk');
    }

    if (selectedWorkshops.value && selectedWorkshops.value.length > 0) {
      list = list.filter(e => {
        return selectedWorkshops.value.some(w => {
          if (w === '工匠' || w === '冒險者配件') return e.cat === '工匠' || e.cat === '冒險者配件';
          return e.cat === w;
        });
      });
    } else if (selectedWorkshop.value !== 'all') {
      list = list.filter(e => {
        if (selectedWorkshop.value === '工匠' || selectedWorkshop.value === '冒險者配件') {
          return e.cat === '工匠' || e.cat === '冒險者配件';
        }
        return e.cat === selectedWorkshop.value;
      });
    }

    if (selectedMajorTiers.value && selectedMajorTiers.value.length > 0) {
      list = list.filter(e => {
        const baseT = e.tier.split('.')[0];
        return selectedMajorTiers.value.includes(baseT) || selectedMajorTiers.value.includes('T' + baseT);
      });
    } else if (selectedMajorTier.value !== 'all') {
      list = list.filter(e => {
        const baseT = e.tier.split('.')[0];
        return baseT === selectedMajorTier.value || ('T' + baseT) === selectedMajorTier.value;
      });
    }

    if (selectedEnchants.value && selectedEnchants.value.length > 0) {
      list = list.filter(e => {
        const enc = e.tier.includes('.') ? e.tier.split('.')[1] : '0';
        return selectedEnchants.value.includes(enc);
      });
    } else if (selectedEnchant.value !== 'all') {
      list = list.filter(e => {
        const enc = e.tier.includes('.') ? e.tier.split('.')[1] : '0';
        return enc === selectedEnchant.value;
      });
    }

    if (selectedTier.value !== 'all') {
      list = list.filter(e => e.tier === selectedTier.value || ('T' + e.tier) === selectedTier.value);
    }

    if (artifactFilter.value === 'non_artifact') {
      list = list.filter(e => !e.is_artifact);
    } else if (artifactFilter.value === 'artifact') {
      list = list.filter(e => !!e.is_artifact);
    } else if (['rune', 'soul', 'relic', 'avalon'].includes(artifactFilter.value)) {
      list = list.filter(e => e.is_artifact && e.artifact_tier === artifactFilter.value);
    }

    if (onlyDailyBonus.value && (dailyBonus1.value.enabled || dailyBonus2.value.enabled)) {
      list = list.filter(e => isItemInDailyBonus(e));
    }

    if (profitFilter.value !== 'all') {
      list = list.filter(e => getItemProfit(e) > 0);
    }

    if (searchQuery.value.trim()) {
      const q = searchQuery.value.trim().toLowerCase();
      list = list.filter(e =>
        e.name.toLowerCase().includes(q) ||
        e.subcat.toLowerCase().includes(q) ||
        (e.artifact_name && e.artifact_name.toLowerCase().includes(q)) ||
        e.tier.includes(q)
      );
    }

    list = [...list].sort((a, b) => {
      const aStock = (a.craftable_qty === undefined || a.craftable_qty === null || a.craftable_qty > 0) ? 1 : 0;
      const bStock = (b.craftable_qty === undefined || b.craftable_qty === null || b.craftable_qty > 0) ? 1 : 0;
      if (aStock !== bStock) return bStock - aStock;

      if (sortBy.value === 'potential_desc' || sortBy.value === 'batch_profit_desc') {
        const aHasVol = (a.daily_avg_vol || 0) > 0 ? 1 : 0;
        const bHasVol = (b.daily_avg_vol || 0) > 0 ? 1 : 0;
        if (aHasVol !== bHasVol) return bHasVol - aHasVol;
      }

      if (sortBy.value === 'batch_profit_desc') {
        return getBatchProfit(b) - getBatchProfit(a);
      } else if (sortBy.value === 'potential_desc') {
        return getItemDailyPotential(b) - getItemDailyPotential(a);
      } else if (sortBy.value === 'focus_efficiency_desc') {
        return getItemSilverPerFocus(b) - getItemSilverPerFocus(a);
      } else if (sortBy.value === 'bubble_desc') {
        return (b.bubble_ratio || 0) - (a.bubble_ratio || 0);
      } else if (sortBy.value === 'safe_batch_desc') {
        return getSafeBatchQty(b) - getSafeBatchQty(a);
      } else if (sortBy.value === 'profit_desc') {
        return getItemProfit(b) - getItemProfit(a);
      } else if (sortBy.value === 'roi_desc') {
        return Number(getItemRoi(b)) - Number(getItemRoi(a));
      } else if (sortBy.value === 'daily_vol_desc') {
        return (b.daily_avg_vol || 0) - (a.daily_avg_vol || 0);
      } else if (sortBy.value === 'vol_7d_desc') {
        return (b.total_7d_vol || 0) - (a.total_7d_vol || 0);
      } else if (sortBy.value === 'history_price_desc') {
        return (b.common_7d_avg || b.avg_price_7d || 0) - (a.common_7d_avg || a.avg_price_7d || 0);
      } else if (sortBy.value === 'price_desc') {
        return getItemPrice(b) - getItemPrice(a);
      } else if (sortBy.value === 'tier_desc') {
        return b.tier.localeCompare(a.tier);
      }
      return 0;
    });

    return list;
  });

  const countCraftableItems = computed(() => {
    return equipments.value.filter(e => (e.craftable_qty !== undefined ? e.craftable_qty >= 1 : e.is_depth_sufficient !== false)).length;
  });

  const radarEmptyDiagnostics = computed(() => {
    const q = searchQuery.value.trim().toLowerCase();
    const matchedAll = q
      ? equipments.value.filter(e =>
          e.name.toLowerCase().includes(q) ||
          e.subcat.toLowerCase().includes(q) ||
          e.tier.includes(q)
        )
      : equipments.value;
    const feeFactor = 1.0 - (effectiveTaxPct.value / 100.0);
    const calcProfit = (e, isFocus) => {
      const p = getItemPrice(e);
      if (p <= 0) return -1;
      const cost = getItemCost(e, isFocus);
      if (cost <= 0) return -1;
      return Math.round(p * feeFactor - cost - getItemStationFee(e) + getItemJournalSubsidy(e));
    };
    const isCraftOk = (e) => (e.craftable_qty !== undefined ? e.craftable_qty >= 1 : e.is_depth_sufficient !== false);
    const isCurFocus = costMode.value === 'focus';
    const ifDisableCraftable = matchedAll.filter(e => profitFilter.value === 'all' || calcProfit(e, isCurFocus) > 0).length;
    const ifSwitchFocus = matchedAll.filter(e => (!onlyCraftable.value || isCraftOk(e)) && calcProfit(e, true) > 0).length;
    const ifSwitchFocusNoCraftFilter = matchedAll.filter(e => calcProfit(e, true) > 0).length;
    const blockers = [];
    if (onlyCraftable.value && ifDisableCraftable > 0) blockers.push(`僅看現貨可造 (放寬後可得 ${ifDisableCraftable} 件)`);
    if (!isCurFocus && ifSwitchFocus > 0) blockers.push(`無專注模式 (切換「下專注」可得 ${ifSwitchFocus} 件)`);
    if (profitFilter.value !== 'all' && matchedAll.length > 0 && ifDisableCraftable === 0 && (!isCurFocus ? ifSwitchFocus === 0 : true)) {
      blockers.push(`僅看可賺 (目前無專注皆虧損或無收單；若含虧損共有 ${matchedAll.length} 件)`);
    }
    return {
      query: searchQuery.value.trim(),
      totalMatchingSearch: matchedAll.length,
      ifDisableCraftable,
      ifSwitchFocus,
      ifSwitchFocusNoCraftFilter,
      blockers,
    };
  });

  const rescueClearSearch = () => {
    searchQuery.value = '';
  };

  const rescueDisableCraftable = () => {
    onlyCraftable.value = false;
  };

  const rescueSwitchFocus = () => {
    costMode.value = 'focus';
  };

  const rescueShowAllRadar = () => {
    onlyCraftable.value = false;
    profitFilter.value = 'all';
    isVolumeOnly.value = false;
    onlyDailyBonus.value = false;
    activeStageFilter.value = 0;
  };

  const totalPages = computed(() => Math.ceil(filteredEquipments.value.length / pageSize.value) || 1);

  const pagedEquipments = computed(() => {
    const start = (currentPage.value - 1) * pageSize.value;
    return filteredEquipments.value.slice(start, start + pageSize.value);
  });

  const materialGroups = computed(() => {
    const groups = [
      { name: '木材', icon: '🪵', items: [] },
      { name: '皮革', icon: '🥋', items: [] },
      { name: '金屬條', icon: '⛓️', items: [] },
      { name: '布料', icon: '🧵', items: [] },
    ];
    const q = priceCheckerSearch.value.trim().toLowerCase();
    const tierF = priceCheckerTier.value;
    materials.value.forEach(m => {
      if (tierF !== 'all' && !String(m.tier).startsWith(tierF + '.') && String(m.tier) !== tierF) return;
      if (q) {
        const hay = `${m.mat_name} T${m.tier} ${m.api_id} ${m.refining_city_zh || ''}`.toLowerCase();
        if (!hay.includes(q)) return;
      }
      const g = groups.find(x => x.name === m.mat_name);
      if (g) g.items.push(m);
    });
    groups.forEach(g => g.items.sort((a, b) => a.tier.localeCompare(b.tier)));
    return groups;
  });

  // 全城查價網：神器元件篩選、分頁、刷新與手動鎖價
  const refreshArtifacts = async () => {
    if (isRefreshingArtifacts.value || isScanning.value) return;
    isRefreshingArtifacts.value = true;
    artifactsRefreshMsg.value = '正在抓取 420 款神器元件與附魔石全城報價...';
    try {
      const res = await apiRefreshArtifacts();
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      if (data.success) {
        if (data.artifacts) {
          artifacts.value = data.artifacts;
          try { localStorage.setItem('albion_artifacts_cache', JSON.stringify(data.artifacts)); } catch (e) {}
        }
        if (data.enchant_mats) {
          enchantMats.value = data.enchant_mats;
        }
        artifactsRefreshMsg.value = `神器行情更新完成 (${data.count || 0} 款，耗時 ${data.elapsed}s)`;
        copyTextWithFeedback(`已同步 ${data.count || 0} 款神器元件全城報價`, '神器行情已更新');
        if (equipments.value.length > 0) {
          await loadRadarData();
        }
      } else {
        artifactsRefreshMsg.value = data.error || '神器刷新失敗';
      }
    } catch (e) {
      console.error('刷新神器行情失敗:', e);
      artifactsRefreshMsg.value = '連線異常，請稍後再試';
    } finally {
      isRefreshingArtifacts.value = false;
      setTimeout(() => { artifactsRefreshMsg.value = ''; }, 4000);
    }
  };

  const startEditArtifactPrice = (art, city) => {
    if (!art || !city) return;
    editingArtKey.value = `${art.api_id}_${city}`;
    const cInfo = (art.city_prices || {})[city] || {};
    editingArtPrice.value = cInfo.sell_min > 0 ? cInfo.sell_min : null;
  };

  const cancelEditArtifactPrice = () => {
    editingArtKey.value = null;
    editingArtPrice.value = null;
  };

  const saveManualArtifactPrice = async (art, city, clearManual = false) => {
    if (!art || !city || isSavingManualArt.value) return;
    const priceVal = clearManual ? 0 : Math.round(Number(editingArtPrice.value || 0));
    if (!clearManual && priceVal <= 0) return;
    isSavingManualArt.value = true;
    try {
      const res = await apiSaveManualArtifactPrice({
        api_id: art.api_id,
        city,
        price: priceVal,
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      if (data.success && data.artifacts) {
        artifacts.value = data.artifacts;
        try { localStorage.setItem('albion_artifacts_cache', JSON.stringify(data.artifacts)); } catch (e) {}
        cancelEditArtifactPrice();
        copyTextWithFeedback(
          clearManual ? `已清除 ${art.tier_label} ${art.artifact_name} 手動價` : `${art.tier_label} ${art.artifact_name} (${city}) 已鎖定 ${formatNumber(priceVal)}`,
          '神器報價已同步'
        );
        if (equipments.value.length > 0) {
          await loadRadarData();
        }
      }
    } catch (e) {
      console.error('儲存神器手動報價失敗:', e);
      alert('儲存神器報價失敗: ' + e.message);
    } finally {
      isSavingManualArt.value = false;
    }
  };

  const filteredPriceCheckerArtifacts = computed(() => {
    let list = artifacts.value || [];
    if (priceCheckerTier.value !== 'all') {
      list = list.filter(a => String(a.base_tier) === String(priceCheckerTier.value));
    }
    if (priceCheckerArtTier.value !== 'all') {
      list = list.filter(a => a.artifact_tier === priceCheckerArtTier.value);
    }
    if (priceCheckerWorkshop.value !== 'all') {
      list = list.filter(a => a.cat === priceCheckerWorkshop.value);
    }
    const q = priceCheckerSearch.value.trim().toLowerCase();
    if (q) {
      list = list.filter(a =>
        (a.artifact_name && a.artifact_name.toLowerCase().includes(q)) ||
        (a.equip_name && a.equip_name.toLowerCase().includes(q)) ||
        (a.subcat && a.subcat.toLowerCase().includes(q)) ||
        (a.api_id && a.api_id.toLowerCase().includes(q))
      );
    }
    return list;
  });

  const priceCheckerArtifactPageSize = 30;
  const priceCheckerArtifactTotalPages = computed(() =>
    Math.ceil(filteredPriceCheckerArtifacts.value.length / priceCheckerArtifactPageSize) || 1
  );
  const paginatedPriceCheckerArtifacts = computed(() => {
    const start = (priceCheckerPage.value - 1) * priceCheckerArtifactPageSize;
    return filteredPriceCheckerArtifacts.value.slice(start, start + priceCheckerArtifactPageSize);
  });

  const filteredPriceCheckerEnchant = computed(() => {
    let list = enchantMats.value || [];
    if (priceCheckerTier.value !== 'all') {
      list = list.filter(e => String(e.base_tier) === String(priceCheckerTier.value));
    }
    const q = priceCheckerSearch.value.trim().toLowerCase();
    if (q) {
      list = list.filter(e =>
        (e.mat_name && e.mat_name.toLowerCase().includes(q)) ||
        (e.api_id && e.api_id.toLowerCase().includes(q))
      );
    }
    return list;
  });

  const artifactsQuotedCount = computed(() =>
    (artifacts.value || []).filter(a => (a.best_royal_price || 0) > 0 || (a.caerleon_price || 0) > 0).length
  );

  const toggleExpand = (id) => {
    const idx = expandedIds.value.indexOf(id);
    if (idx >= 0) expandedIds.value.splice(idx, 1);
    else expandedIds.value.push(id);
  };

  const triggerScan = async () => {
    isScanning.value = true;
    scanProgressMsg.value = '正在更新...';
    try {
      const res = await apiTriggerScan();
      if (!res.ok) {
        const errBody = await res.text();
        throw new Error(`伺服器回應異常 (${res.status}): ${errBody.slice(0, 100)}`);
      }
      const data = await res.json();
      if (data.success) {
        await loadRadarData();
        scanProgressMsg.value = `更新成功 (耗時 ${data.elapsed.toFixed(1)} 秒)`;
      }
    } catch (e) {
      scanProgressMsg.value = '連線失敗';
    } finally {
      isScanning.value = false;
    }
  };

  const goToRadarPage = (targetPage) => {
    const maxP = totalPages.value || 1;
    const clamped = Math.max(1, Math.min(maxP, parseInt(targetPage, 10) || 1));
    currentPage.value = clamped;
    radarPageInput.value = clamped;
    const el = document.getElementById('radar-table-top');
    if (el && typeof el.scrollIntoView === 'function') {
      el.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  };

  const openGlossary = (key = null) => {
    activeGlossaryKey.value = key || null;
    showGlossaryModal.value = true;
  };

  const saveSettings = async () => {
    settingsForm.value.rrrNoFocusPct = Math.round((parseFloat(settingsForm.value.rrrNoFocusPct) || 15.2) * 10) / 10;
    settingsForm.value.rrrFocusPct = Math.round((parseFloat(settingsForm.value.rrrFocusPct) || 47.9) * 10) / 10;
    instantTaxPct.value = Math.round((parseFloat(instantTaxPct.value) || 4.0) * 10) / 10;
    orderFeePct.value = Math.round((parseFloat(orderFeePct.value) || 2.5) * 10) / 10;
    try {
      const res = await apiSaveConfig({
        server: settingsForm.value.server,
        rrr_no_focus: settingsForm.value.rrrNoFocusPct / 100.0,
        rrr_focus: settingsForm.value.rrrFocusPct / 100.0,
        tax: instantTaxPct.value / 100.0,
        order_fee: orderFeePct.value / 100.0,
        sell_mode: sellMode.value,
        journal_subsidy: journalSubsidyMode.value !== 'off',
        journal_mode: journalSubsidyMode.value,
        safe_batch_pct: safeBatchPct.value,
        safe_batch_cap: safeBatchCap.value,
        royal_batch_qty: royalBatchQty.value,
        bubble_threshold: bubbleThreshold.value,
        custom_rune_prices: customRunePrices.value,
      });
      const data = await res.json();
      if (data.success) {
        showSettingsModal.value = false;
        await loadRadarData();
      }
    } catch (e) {
      alert(e.message);
    }
  };

  return {
    materialsFreshCount,
    materialsRefiningFreshCount,
    materialsMissingCaerleonCount,
    materialsMissingRefiningCount,
    materialsMissingQuoteCount,
    materialsStaleCount,
    materialsExpiredCount,
    refreshMaterials,
    refreshArtifacts,
    startEditMaterialPrice,
    cancelEditMaterialPrice,
    saveManualMaterialPrice,
    startEditArtifactPrice,
    cancelEditArtifactPrice,
    saveManualArtifactPrice,
    filteredPriceCheckerArtifacts,
    paginatedPriceCheckerArtifacts,
    priceCheckerArtifactTotalPages,
    filteredPriceCheckerEnchant,
    artifactsQuotedCount,
    toggleWorkshop,
    resetWorkshops,
    toggleMajorTier,
    resetMajorTiers,
    toggleEnchant,
    resetEnchants,
    getEffectiveRunePrice,
    recomputeItemRuneEnchant,
    recomputeItemRoyalDepth,
    saveCustomRunePrices,
    resetRunePrices,
    toggleVolumeOnly,
    effectiveTaxPct,
    setSellMode,
    journalSubsidyLabel,
    getItemBonusInfo,
    isItemInDailyBonus,
    getItemRrr,
    calcBonusRrr,
    dailyBonusItemCount,
    getItemStationFee,
    getItemCost,
    serverNameText,
    benchmarkLabel,
    getItemPrice,
    isItemPriceFromHistory,
    getWeeklyAvgProfit,
    getSafeBatchInfo,
    getSafeBatchQty,
    canAddRadarBatch,
    getBatchProfit,
    getItemJournalSubsidy,
    getItemProfit,
    getItemRoi,
    getItemDailyPotential,
    getItemSilverPerFocus,
    getRealisticDailyPotential,
    getQualityProfit,
    countProfitableNoFocus,
    countProfitableFocus,
    countProfitableFocusOnly,
    countProfitableCraftable,
    activeRadarFilterTags,
    radarEmptyDiagnostics,
    rescueClearSearch,
    rescueDisableCraftable,
    rescueSwitchFocus,
    rescueShowAllRadar,
    maxProfitItem,
    maxPotentialItem,
    filteredEquipments,
    countCraftableItems,
    totalPages,
    pagedEquipments,
    goToRadarPage,
    openGlossary,
    materialGroups,
    toggleExpand,
    loadRadarData,
    triggerScan,
    saveSettings,
  };
}
