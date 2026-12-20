// 專精配置、多重擲骰品質機率、專注效率 FCE 與系統備份還原
import { apiGetSpecs, apiSaveSpecs, apiRestoreLedger } from './api.js?v=20261220b';
import { CRAFTING_BASE_FOCUS_PER_MAT, safeParseLocalStorage } from './utils.js?v=20261220b';

export function useSpecs(state, ledger, hooks = {}) {
  const { computed, watch } = window.Vue;
  const {
    innerSpec,
    outerSpec,
    foodType,
    itemSpecs,
    masterySpecs,
    refiningSpecs,
    userBaseCapital,
    mammothTarget,
    customRunePrices,
    customEmvPrices,
    royalSellChannel,
    royalEmvDiscountPct,
    royalEmvTaxPct,
    equipments,
    equipmentDefinitions,
    specsWorkshop,
    specsSubTab,
    specsArtifactFilter,
    specsSearchQuery,
    expandedSpecGroups,
    onlyNotMaxSpecs,
    costMode,
    dailyQuests,
    ledgerRecords,
    batchList,
    copyTextWithFeedback,
  } = state;

  let isHydratingSpecs = false;
  let specsSaveTimer = null;

  const saveSpecsToFile = (notify = false) => {
    const ts = Date.now();
    localStorage.setItem('albion_specs_updated_at', String(ts));
    if (specsSaveTimer) clearTimeout(specsSaveTimer);
    specsSaveTimer = setTimeout(async () => {
      try {
        const payload = {
          inner_spec: innerSpec.value,
          outer_spec: outerSpec.value,
          food_type: 'kraken',
          item_specs: itemSpecs.value,
          mastery_specs: masterySpecs.value,
          refining_specs: refiningSpecs.value,
          user_base_capital: userBaseCapital.value,
          mammoth_target: mammothTarget.value,
          rune_custom_prices: customRunePrices.value,
          custom_emv_prices: customEmvPrices.value,
          royal_sell_channel: royalSellChannel.value,
          royal_emv_discount: royalEmvDiscountPct.value,
          royal_emv_tax: royalEmvTaxPct.value,
          updated_at: ts,
        };
        const res = await apiSaveSpecs(payload);
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const resData = await res.json();
        if (resData.data && resData.data.updated_at) {
          localStorage.setItem('albion_specs_updated_at', String(resData.data.updated_at));
        }
        if (resData.success && notify) {
          copyTextWithFeedback('✓ 專精與本金已儲存至 data/specs.json (已同步本地快取)', '檔案已保存');
        }
      } catch (e) {
        console.error('[錯誤] 保存專精至檔案失敗:', e);
      }
    }, notify ? 0 : 400);
  };

  watch(innerSpec, (val) => { localStorage.setItem('albion_inner_spec', val); if (!isHydratingSpecs) saveSpecsToFile(false); });
  watch(outerSpec, (val) => { localStorage.setItem('albion_outer_spec', val); if (!isHydratingSpecs) saveSpecsToFile(false); });
  watch(foodType, (val) => { localStorage.setItem('albion_food_type', val); if (!isHydratingSpecs) saveSpecsToFile(false); });
  watch(userBaseCapital, (val) => { localStorage.setItem('albion_base_capital', (val || 0).toString()); saveSpecsToFile(false); });
  watch(mammothTarget, (val) => { localStorage.setItem('albion_mammoth_target', (val || 360000000).toString()); saveSpecsToFile(false); });

  const loadSpecsData = async () => {
    try {
      const res = await apiGetSpecs();
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      if (data) {
        const localItemSpecs = safeParseLocalStorage('albion_item_specs', {});
        const localMasterySpecs = safeParseLocalStorage('albion_mastery_specs', {});
        const serverTs = Number(data.updated_at || 0);
        const localTs = Number(localStorage.getItem('albion_specs_updated_at') || 0);
        const hasServerCustomSpecs = (data.item_specs && Object.keys(data.item_specs).length > 0) ||
                                     (data.mastery_specs && Object.keys(data.mastery_specs).length > 0);
        const hasLocalCustomSpecs = Object.keys(localItemSpecs).length > 0 || Object.keys(localMasterySpecs).length > 0;

        isHydratingSpecs = true;
        try {
          if (serverTs >= localTs && (hasServerCustomSpecs || !hasLocalCustomSpecs || serverTs > 0)) {
            if (data.inner_spec !== undefined) {
              innerSpec.value = data.inner_spec;
              localStorage.setItem('albion_inner_spec', String(data.inner_spec));
            }
            if (data.outer_spec !== undefined) {
              outerSpec.value = data.outer_spec;
              localStorage.setItem('albion_outer_spec', String(data.outer_spec));
            }
            foodType.value = 'kraken';

            if (data.item_specs && typeof data.item_specs === 'object') {
              itemSpecs.value = { ...localItemSpecs, ...data.item_specs };
              localStorage.setItem('albion_item_specs', JSON.stringify(itemSpecs.value));
            }
            if (data.mastery_specs && typeof data.mastery_specs === 'object') {
              masterySpecs.value = { ...localMasterySpecs, ...data.mastery_specs };
              localStorage.setItem('albion_mastery_specs', JSON.stringify(masterySpecs.value));
            }
            if (data.refining_specs && typeof data.refining_specs === 'object' && Object.keys(data.refining_specs).length > 0) {
              refiningSpecs.value = { ...refiningSpecs.value, ...data.refining_specs };
              localStorage.setItem('albion_refining_specs', JSON.stringify(refiningSpecs.value));
            }
            if (data.user_base_capital !== undefined && data.user_base_capital !== null) {
              userBaseCapital.value = data.user_base_capital;
              localStorage.setItem('albion_base_capital', String(data.user_base_capital));
            }
            if (data.mammoth_target !== undefined && data.mammoth_target !== null) {
              mammothTarget.value = data.mammoth_target;
              localStorage.setItem('albion_mammoth_target', String(data.mammoth_target));
            }
            if (data.rune_custom_prices && typeof data.rune_custom_prices === 'object') {
              customRunePrices.value = data.rune_custom_prices;
              localStorage.setItem('albion_custom_rune_prices', JSON.stringify(data.rune_custom_prices));
              if (hooks.recomputeEquipment) {
                equipments.value.forEach(hooks.recomputeEquipment);
              }
            }
            if (data.custom_emv_prices && typeof data.custom_emv_prices === 'object') {
              customEmvPrices.value = { ...customEmvPrices.value, ...data.custom_emv_prices };
              localStorage.setItem('albion_custom_emv_prices', JSON.stringify(customEmvPrices.value));
            }
            if (data.royal_sell_channel) {
              royalSellChannel.value = data.royal_sell_channel;
            }
            if (data.royal_emv_discount !== undefined && data.royal_emv_discount !== null) {
              royalEmvDiscountPct.value = Number(data.royal_emv_discount);
            }
            if (data.royal_emv_tax !== undefined && data.royal_emv_tax !== null) {
              royalEmvTaxPct.value = Number(data.royal_emv_tax);
            }
            if (serverTs > 0) {
              localStorage.setItem('albion_specs_updated_at', String(serverTs));
            }
          } else if (hasLocalCustomSpecs || localTs > serverTs) {
            itemSpecs.value = { ...(data.item_specs || {}), ...localItemSpecs };
            masterySpecs.value = { ...(data.mastery_specs || {}), ...localMasterySpecs };
            localStorage.setItem('albion_item_specs', JSON.stringify(itemSpecs.value));
            localStorage.setItem('albion_mastery_specs', JSON.stringify(masterySpecs.value));
            saveSpecsToFile(false);
          }
        } finally {
          setTimeout(() => { isHydratingSpecs = false; }, 0);
        }

        console.log('[系統] 成功同步專精與資產配置');
      }
    } catch (e) {
      console.warn('[警告] 讀取專精檔案失敗，沿用瀏覽器快取:', e);
    }
  };

  const manualSaveSpecs = () => {
    saveSpecsToFile(true);
  };

  const exportAppSettings = () => {
    const backup = {
      version: '2026.2',
      timestamp: new Date().toISOString(),
      user_base_capital: userBaseCapital.value,
      mammoth_target: mammothTarget.value,
      inner_spec: innerSpec.value,
      outer_spec: outerSpec.value,
      food_type: 'kraken',
      item_specs: itemSpecs.value,
      mastery_specs: masterySpecs.value,
      refining_specs: refiningSpecs.value,
      custom_emv_prices: customEmvPrices.value,
      royal_sell_channel: royalSellChannel.value,
      royal_emv_discount: royalEmvDiscountPct.value,
      royal_emv_tax: royalEmvTaxPct.value,
      daily_quests: dailyQuests.value,
      ledger_records: ledgerRecords.value,
      batch_list: batchList.value,
    };
    const blob = new Blob([JSON.stringify(backup, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    const dStr = new Date().toISOString().split('T')[0];
    a.download = `albion_empire_backup_${dStr}.json`;
    a.click();
    URL.revokeObjectURL(url);
    copyTextWithFeedback('✓ 已成功匯出全系統配置備份檔 (JSON)', '備份下載');
  };

  const importAppSettings = (event) => {
    const file = event.target.files && event.target.files[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = async (e) => {
      try {
        const data = JSON.parse(e.target.result);
        if (data.inner_spec !== undefined) innerSpec.value = data.inner_spec;
        if (data.outer_spec !== undefined) outerSpec.value = data.outer_spec;
        foodType.value = 'kraken';
        if (data.item_specs && typeof data.item_specs === 'object') {
          itemSpecs.value = data.item_specs;
          localStorage.setItem('albion_item_specs', JSON.stringify(data.item_specs));
        }
        if (data.mastery_specs && typeof data.mastery_specs === 'object') {
          masterySpecs.value = data.mastery_specs;
          localStorage.setItem('albion_mastery_specs', JSON.stringify(data.mastery_specs));
        }
        if (data.refining_specs && typeof data.refining_specs === 'object') {
          refiningSpecs.value = { ...refiningSpecs.value, ...data.refining_specs };
          localStorage.setItem('albion_refining_specs', JSON.stringify(refiningSpecs.value));
        }
        if (data.custom_emv_prices && typeof data.custom_emv_prices === 'object') {
          customEmvPrices.value = { ...customEmvPrices.value, ...data.custom_emv_prices };
          localStorage.setItem('albion_custom_emv_prices', JSON.stringify(customEmvPrices.value));
        }
        if (data.royal_sell_channel) {
          royalSellChannel.value = data.royal_sell_channel;
        }
        if (data.royal_emv_discount !== undefined && data.royal_emv_discount !== null) {
          royalEmvDiscountPct.value = Number(data.royal_emv_discount);
        }
        if (data.royal_emv_tax !== undefined && data.royal_emv_tax !== null) {
          royalEmvTaxPct.value = Number(data.royal_emv_tax);
        }
        if (data.user_base_capital !== undefined) {
          userBaseCapital.value = data.user_base_capital;
          localStorage.setItem('albion_base_capital', data.user_base_capital.toString());
        }
        if (data.mammoth_target !== undefined) {
          mammothTarget.value = data.mammoth_target;
          localStorage.setItem('albion_mammoth_target', data.mammoth_target.toString());
        }
        if (data.daily_quests) {
          dailyQuests.value = data.daily_quests;
          localStorage.setItem('albion_daily_quests', JSON.stringify(data.daily_quests));
        }
        if (data.ledger_records && Array.isArray(data.ledger_records)) {
          ledgerRecords.value = data.ledger_records;
          localStorage.setItem('albion_ledger_records', JSON.stringify(data.ledger_records));
          apiRestoreLedger(data.ledger_records)
            .then(() => ledger.loadLedgerData())
            .catch(err => console.warn('同步後端記帳本失敗:', err));
        }
        if (data.batch_list) {
          batchList.value = data.batch_list;
          localStorage.setItem('albion_batch_list', JSON.stringify(data.batch_list));
        }

        saveSpecsToFile(false);
        copyTextWithFeedback('✓ 成功匯入上次設定與記帳數據！', '匯入成功');
      } catch (err) {
        alert('解析備份檔案失敗: ' + err.message);
      }
    };
    reader.readAsText(file);
    event.target.value = '';
  };

  const getItemSpec = (baseId) => {
    if (!baseId) return 100;
    return itemSpecs.value[baseId] !== undefined ? itemSpecs.value[baseId] : 100;
  };

  const setItemSpec = (baseId, val) => {
    if (!baseId) return;
    itemSpecs.value[baseId] = Math.max(0, Math.min(100, parseInt(val) || 0));
    localStorage.setItem('albion_item_specs', JSON.stringify(itemSpecs.value));
    saveSpecsToFile(false);
  };

  const getMasterySpec = (subcat) => {
    if (!subcat) return 100;
    return masterySpecs.value[subcat] !== undefined ? masterySpecs.value[subcat] : 100;
  };

  const setMasterySpec = (subcat, val) => {
    if (!subcat) return;
    masterySpecs.value[subcat] = Math.max(0, Math.min(100, parseInt(val) || 0));
    localStorage.setItem('albion_mastery_specs', JSON.stringify(masterySpecs.value));
    saveSpecsToFile(false);
  };

  const setAllSpecs = (val) => {
    const targetVal = Math.max(0, Math.min(100, parseInt(val) || 0));
    equipmentDefinitions.value.forEach(eq => {
      itemSpecs.value[eq.id] = targetVal;
      masterySpecs.value[eq.subcat] = targetVal;
    });
    localStorage.setItem('albion_item_specs', JSON.stringify(itemSpecs.value));
    localStorage.setItem('albion_mastery_specs', JSON.stringify(masterySpecs.value));
    saveSpecsToFile(false);
  };

  const setSubcatSpecs = (subcat, val) => {
    const targetVal = Math.max(0, Math.min(100, parseInt(val) || 0));
    masterySpecs.value[subcat] = targetVal;
    equipmentDefinitions.value.filter(eq => eq.subcat === subcat).forEach(eq => {
      itemSpecs.value[eq.id] = targetVal;
    });
    localStorage.setItem('albion_item_specs', JSON.stringify(itemSpecs.value));
    localStorage.setItem('albion_mastery_specs', JSON.stringify(masterySpecs.value));
    saveSpecsToFile(false);
  };

  watch(equipments, (eqList) => {
    if (equipmentDefinitions.value.length === 0 && eqList && eqList.length > 0) {
      const seen = new Set();
      const defs = [];
      eqList.forEach(eq => {
        if (eq.base_id && !seen.has(eq.base_id)) {
          seen.add(eq.base_id);
          defs.push({
            id: eq.base_id,
            name: eq.name.replace(/^T[0-9]\.[0-9]\s+/, ''),
            cat: eq.cat,
            subcat: eq.subcat,
          });
        }
      });
      if (defs.length > 0) equipmentDefinitions.value = defs;
    }
  }, { immediate: true });

  const groupedDefinitions = computed(() => {
    let list = equipmentDefinitions.value;
    if (specsWorkshop.value !== 'all') {
      list = list.filter(eq => {
        if (specsWorkshop.value === '工匠' || specsWorkshop.value === '冒險者配件') {
          return eq.cat === '工匠' || eq.cat === '冒險者配件';
        }
        if (specsWorkshop.value === '戰士鐵匠鋪' || specsWorkshop.value === '戰士工坊') {
          return eq.cat === '戰士鐵匠鋪' || eq.cat === '戰士工坊';
        }
        return eq.cat === specsWorkshop.value;
      });
    }
    if (specsArtifactFilter.value === 'non_artifact') {
      list = list.filter(eq => !eq.is_artifact);
    } else if (specsArtifactFilter.value === 'artifact') {
      list = list.filter(eq => !!eq.is_artifact);
    } else if (['rune', 'soul', 'relic', 'avalon'].includes(specsArtifactFilter.value)) {
      list = list.filter(eq => eq.is_artifact && eq.artifact_tier === specsArtifactFilter.value);
    }
    if (specsSearchQuery.value.trim()) {
      const q = specsSearchQuery.value.trim().toLowerCase();
      list = list.filter(eq =>
        (eq.name && eq.name.toLowerCase().includes(q)) ||
        (eq.subcat && eq.subcat.toLowerCase().includes(q)) ||
        (eq.artifact_name && eq.artifact_name.toLowerCase().includes(q))
      );
    }
    if (onlyNotMaxSpecs.value) {
      list = list.filter(eq => getItemSpec(eq.id) < 100 || getMasterySpec(eq.subcat) < 100);
    }
    const groups = {};
    list.forEach(eq => {
      const key = `${eq.cat}_${eq.subcat}`;
      if (!groups[key]) {
        groups[key] = {
          key,
          cat: eq.cat,
          subcat: eq.subcat,
          items: [],
        };
      }
      groups[key].items.push(eq);
    });
    return Object.values(groups);
  });

  const isDefaultAllMaxSpecs = computed(() => {
    const iKeys = Object.keys(itemSpecs.value || {});
    const mKeys = Object.keys(masterySpecs.value || {});
    if (iKeys.length === 0 && mKeys.length === 0) return true;
    const allItemsMax = iKeys.every(k => Number(itemSpecs.value[k]) === 100);
    const allMasteryMax = mKeys.every(k => Number(masterySpecs.value[k]) === 100);
    return allItemsMax && allMasteryMax && Number(innerSpec.value) === 100 && Number(outerSpec.value) === 100;
  });

  const isSpecGroupExpanded = (groupKey) => {
    if (specsSearchQuery.value.trim() || onlyNotMaxSpecs.value) return true;
    return expandedSpecGroups.value.includes(groupKey);
  };

  const toggleSpecGroup = (groupKey) => {
    const idx = expandedSpecGroups.value.indexOf(groupKey);
    if (idx > -1) expandedSpecGroups.value.splice(idx, 1);
    else expandedSpecGroups.value.push(groupKey);
  };

  const expandAllSpecGroups = () => {
    expandedSpecGroups.value = groupedDefinitions.value.map(g => g.key);
  };

  const collapseAllSpecGroups = () => {
    expandedSpecGroups.value = [];
  };

  const craftingOdds = computed(() => {
    const inner = Math.max(0, Math.min(100, parseInt(innerSpec.value) || 0));
    const outer = Math.max(0, Math.min(100, parseInt(outerSpec.value) || 0));
    const foodBonus = 200;
    const focusBonus = costMode.value === 'focus' ? 50 : 0;

    const qb = (inner * 0.3) + (outer * 2.5) + foodBonus + focusBonus;
    const n = 1.0 + (qb / 100.0);

    const p5 = 1.0 - Math.pow(1.0 - 0.001, n);
    const p4 = (1.0 - Math.pow(1.0 - 0.011, n)) - p5;
    const p3 = (1.0 - Math.pow(1.0 - 0.061, n)) - (p4 + p5);
    const p2 = (1.0 - Math.pow(1.0 - 0.311, n)) - (p3 + p4 + p5);
    const p1 = Math.max(0, 1.0 - (p2 + p3 + p4 + p5));

    return {
      qb: Math.round(qb),
      n: n.toFixed(1),
      q1: p1, q2: p2, q3: p3, q4: p4, q5: p5,
      q1Pct: (p1 * 100).toFixed(1),
      q2Pct: (p2 * 100).toFixed(1),
      q3Pct: (p3 * 100).toFixed(1),
      q4Pct: (p4 * 100).toFixed(1),
      q5Pct: (p5 * 100).toFixed(1),
    };
  });

  const getItemCraftingOdds = (item) => {
    if (!item) return craftingOdds.value;
    const baseId = item.base_id || item.id;
    const subcat = item.subcat;

    const inner = getMasterySpec(subcat);
    const outer = getItemSpec(baseId);
    const foodBonus = 200;
    const focusBonus = costMode.value === 'focus' ? 50 : 0;

    const qb = (inner * 0.3) + (outer * 2.5) + foodBonus + focusBonus;
    const n = 1.0 + (qb / 100.0);

    const p5 = 1.0 - Math.pow(1.0 - 0.001, n);
    const p4 = (1.0 - Math.pow(1.0 - 0.011, n)) - p5;
    const p3 = (1.0 - Math.pow(1.0 - 0.061, n)) - (p4 + p5);
    const p2 = (1.0 - Math.pow(1.0 - 0.311, n)) - (p3 + p4 + p5);
    const p1 = Math.max(0, 1.0 - (p2 + p3 + p4 + p5));

    return {
      qb: Math.round(qb),
      n: n.toFixed(1),
      q1: p1, q2: p2, q3: p3, q4: p4, q5: p5,
      q1Pct: (p1 * 100).toFixed(1),
      q2Pct: (p2 * 100).toFixed(1),
      q3Pct: (p3 * 100).toFixed(1),
      q4Pct: (p4 * 100).toFixed(1),
      q5Pct: (p5 * 100).toFixed(1),
    };
  };

  // 計算單件裝備總專注效率點數 (FCE): 內圈×30 + 自身單品×250 + 同系非神器單品×30 + 同系神器單品×15
  const getItemFocusEfficiency = (item) => {
    if (!item) return { eff: 0, inner: 100, outer: 100, mutualSpecSum: 100, siblingCount: 1 };
    const baseId = item.base_id || item.id || (item.api_id ? item.api_id.replace(/^T\d+_/, '').replace(/@\d+$/, '') : '');
    const inner = getMasterySpec(item.subcat);
    const outer = getItemSpec(baseId);
    const siblings = equipmentDefinitions.value.filter(eq => eq.subcat === item.subcat && (!item.cat || eq.cat === item.cat));
    let mutualEff = outer * 30;
    let mutualSpecSum = outer;
    if (siblings.length > 0) {
      mutualEff = 0;
      mutualSpecSum = 0;
      siblings.forEach(sib => {
        if (sib.is_artifact) {
          const val = itemSpecs.value[sib.id] !== undefined ? Math.max(0, Math.min(100, Number(itemSpecs.value[sib.id]) || 0)) : 0;
          mutualEff += val * 15;
          mutualSpecSum += val;
        } else {
          const val = getItemSpec(sib.id);
          mutualEff += val * 30;
          mutualSpecSum += val;
        }
      });
    }
    const eff = (inner * 30) + (outer * 250) + mutualEff;
    return { eff, inner, outer, mutualSpecSum, siblingCount: siblings.length || 1 };
  };

  // 依據阿爾比恩官方公式與當前星盤專精動態計算單件製造所需專注點
  const getItemFocusCost = (item, overrideTier = null) => {
    if (!item) return 0;
    const tierStr = overrideTier || item.tier || '4.0';
    const parts = String(tierStr).split('.');
    const t = parseInt(parts[0]) || 4;
    const e = parseInt(parts[1]) || 0;
    const eqTier = t + e;

    let basePerMat = 53.625;
    if (CRAFTING_BASE_FOCUS_PER_MAT[eqTier]) {
      basePerMat = CRAFTING_BASE_FOCUS_PER_MAT[eqTier];
    } else if (eqTier < 4) {
      basePerMat = 53.625 * Math.pow(0.57, 4 - eqTier);
    } else {
      basePerMat = 4714.375 * Math.pow(1.75, eqTier - 12);
    }

    let totalMats = 8;
    if (item.recipe && typeof item.recipe === 'object') {
      const vals = Object.values(item.recipe);
      if (vals.length > 0) {
        totalMats = vals.reduce((a, b) => a + b, 0);
      }
    }
    const baseFocus = totalMats * basePerMat;

    const { eff } = getItemFocusEfficiency(item);
    const ratio = Math.pow(0.5, eff / 10000.0);
    return Math.max(1, Math.round(baseFocus * ratio));
  };

  return {
    loadSpecsData,
    saveSpecsToFile,
    manualSaveSpecs,
    exportAppSettings,
    importAppSettings,
    getItemSpec,
    setItemSpec,
    getMasterySpec,
    setMasterySpec,
    setAllSpecs,
    setSubcatSpecs,
    groupedDefinitions,
    isDefaultAllMaxSpecs,
    isSpecGroupExpanded,
    toggleSpecGroup,
    expandAllSpecGroups,
    collapseAllSpecGroups,
    getItemCraftingOdds,
    craftingOdds,
    getItemFocusEfficiency,
    getItemFocusCost,
  };
}
