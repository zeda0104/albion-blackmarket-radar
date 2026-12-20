// 批量製造、採購清單分拆與訂單簿盤口深度精算
import { apiFetchMarketDepth, apiAddLedger } from './api.js?v=20261220a';
import {
  MAT_NAME_MAP,
  getMaterialApiId,
  getRoyalItemCost,
  computeExactPoolBuyQty,
  formatNumber,
} from './utils.js?v=20261220a';

export function useBatch(state, specs, radar, ledger, royal = null) {
  const { computed, watch } = window.Vue;
  const {
    equipments,
    materials,
    batchList,
    batchSourceMode,
    marketDepthMap,
    isFetchingDepth,
    enableMarketDepth,
    lastDepthFetchTime,
    showDepthModal,
    selectedDepthMat,
    serverKey,
    costMode,
    sellMode,
    instantTaxPct,
    orderFeePct,
    journalSubsidyMode,
    batchDeductLaborer,
    enableStationFee,
    copyTextWithFeedback,
  } = state;

  const { getItemRrr, getItemStationFee, getItemCost, getItemJournalSubsidy, getEffectiveRunePrice } = radar;

  let depthFetchDebounceTimer = null;

  const isAllBatchSelected = computed(() => {
    return batchList.value.length > 0 && batchList.value.every(b => b.selected !== false);
  });

  const selectedBatchCount = computed(() => {
    return batchList.value.filter(b => b.selected !== false).length;
  });

  const toggleSelectAllBatch = (status) => {
    batchList.value.forEach(b => {
      b.selected = !!status;
    });
    localStorage.setItem('albion_batch_list', JSON.stringify(batchList.value));
  };

  const isBatchItemApplicableForRune = (b, eq = null) => {
    if (!b) return false;
    const fullEq = eq || equipments.value.find(e => e.api_id === b.api_id);
    return !!(fullEq && fullEq.rune_enchant && fullEq.rune_enchant.applicable);
  };

  const isBatchItemUsingRune = (b, eq = null) => {
    if (!b) return false;
    const fullEq = eq || equipments.value.find(e => e.api_id === b.api_id);
    if (!fullEq || !fullEq.rune_enchant || !fullEq.rune_enchant.applicable) return false;
    if (b.useRune === true) return true;
    if (b.useRune === false) return false;
    const isRoyal = b.is_royal || (b.craft_city && b.craft_city !== 'Caerleon');
    return !!(isRoyal ? fullEq.rune_enchant.royal_is_cheaper : fullEq.rune_enchant.is_cheaper);
  };

  const getBatchItemJournalsFilled = (fullEq, useRuneEnchant) => {
    if (!fullEq || !fullEq.journal) return 0;
    let singleFilled = fullEq.journal.journals_filled || 0;
    if (fullEq.tier && String(fullEq.tier).endsWith('.1')) {
      let baseFilled = singleFilled;
      if (fullEq.journal.base_journals_filled !== undefined) {
        baseFilled = fullEq.journal.base_journals_filled;
      } else if (fullEq.journal.is_rune_enchant) {
        baseFilled = singleFilled;
      } else if (fullEq.journal.enchant_mult && fullEq.journal.enchant_mult > 1.0) {
        baseFilled = singleFilled / fullEq.journal.enchant_mult;
      } else {
        baseFilled = singleFilled / 1.5;
      }
      singleFilled = useRuneEnchant ? baseFilled : (baseFilled * 1.5);
    }
    return singleFilled;
  };

  const getBatchItemProfit = (b) => {
    const fullEq = equipments.value.find(e => e.api_id === b.api_id);
    if (!fullEq) return { unitProfit: 0, subtotalProfit: 0, roi: '0.0', unitCost: 0, subtotalCost: 0, subtotalRev: 0 };
    const isFocus = b.costMode === 'focus';
    const isRoyal = b.is_royal || (b.craft_city && b.craft_city !== 'Caerleon');
    const qty = b.qty || 1;
    const runeOverride = isBatchItemApplicableForRune(b, fullEq) ? isBatchItemUsingRune(b, fullEq) : null;

    const unitCost = isRoyal
      ? getRoyalItemCost(fullEq, isFocus, runeOverride)
      : getItemCost(fullEq, isFocus, runeOverride);
    const stationFee = isRoyal ? 0 : getItemStationFee(fullEq);
    const effectiveUnitCost = unitCost + (enableStationFee.value ? stationFee : 0);

    let unitRev = 0;
    if (isRoyal && b.sellChannel === 'emv_discount' && royal && royal.getRoyalEffectiveSellPrice) {
      const emvSell = royal.getRoyalEffectiveSellPrice(fullEq);
      const emvFeeFactor = 1.0 - ((royal.getRoyalEffectiveTaxPct ? royal.getRoyalEffectiveTaxPct() : 0) / 100.0);
      unitRev = Math.round(emvSell * emvFeeFactor);
    } else {
      const ordP = fullEq.order_sell_price || Math.max(fullEq.instant_sell_price || 0, fullEq.common_7d_avg || 0);
      const orderFeeFactor = 1.0 - ((instantTaxPct.value + orderFeePct.value) / 100.0);
      unitRev = Math.round(ordP * orderFeeFactor);
    }

    let journalSubsidy = 0;
    if (journalSubsidyMode.value !== 'off') {
      if (isBatchItemApplicableForRune(b, fullEq) && fullEq.journal && fullEq.journal.unit_net_journal !== undefined) {
        const filled = getBatchItemJournalsFilled(fullEq, !!runeOverride);
        journalSubsidy = Math.round(filled * fullEq.journal.unit_net_journal);
      } else {
        journalSubsidy = getItemJournalSubsidy(fullEq);
      }
    }

    const unitProfit = unitRev - effectiveUnitCost + journalSubsidy;
    const subtotalProfit = unitProfit * qty;
    const subtotalCost = effectiveUnitCost * qty;
    const subtotalRev = unitRev * qty;
    const roi = effectiveUnitCost > 0 ? ((unitProfit / effectiveUnitCost) * 100).toFixed(1) : '0.0';

    return {
      unitProfit,
      subtotalProfit,
      roi,
      unitCost: effectiveUnitCost,
      subtotalCost,
      subtotalRev,
    };
  };

  const getBatchItemRuneInfo = (b) => {
    const fullEq = equipments.value.find(e => e.api_id === b.api_id);
    if (!fullEq || !fullEq.rune_enchant || !fullEq.rune_enchant.applicable) return null;
    const isRoyal = b.is_royal || (b.craft_city && b.craft_city !== 'Caerleon');
    const useRune = isBatchItemUsingRune(b, fullEq);
    const directCostNf = isRoyal
      ? (fullEq.rune_enchant.royal_direct_cost_no_focus || 0)
      : (fullEq.rune_enchant.direct_cost_no_focus || 0);
    const enchantCostNf = isRoyal
      ? (fullEq.rune_enchant.royal_enchant_cost_no_focus || 0)
      : (fullEq.rune_enchant.enchant_cost_no_focus || 0);
    const diffSilver = (directCostNf > 0 && enchantCostNf > 0) ? (directCostNf - enchantCostNf) : 0;
    return {
      useRune,
      isCheaper: !!(isRoyal ? fullEq.rune_enchant.royal_is_cheaper : fullEq.rune_enchant.is_cheaper),
      savedSilver: isRoyal ? fullEq.rune_enchant.royal_saved_silver : fullEq.rune_enchant.saved_silver,
      diffSilver,
      runeCount: fullEq.rune_enchant.rune_count,
      runePrice: fullEq.rune_enchant.rune_price,
      runeId: fullEq.rune_enchant.rune_id,
    };
  };

  const getBatchItemRuneEnchant = (b) => {
    const info = getBatchItemRuneInfo(b);
    return (info && info.useRune) ? info : null;
  };

  const toggleBatchItemRune = (b) => {
    if (!isBatchItemApplicableForRune(b)) return;
    b.useRune = !isBatchItemUsingRune(b);
    localStorage.setItem('albion_batch_list', JSON.stringify(batchList.value));
  };

  const hasBatchRuneItems = computed(() => batchList.value.some(b => isBatchItemApplicableForRune(b)));

  const isAllBatchRuneEnabled = computed(() => {
    const runeItems = batchList.value.filter(b => isBatchItemApplicableForRune(b));
    return runeItems.length > 0 && runeItems.every(b => isBatchItemUsingRune(b));
  });

  const toggleAllBatchRunes = (enabled) => {
    batchList.value.forEach(b => {
      if (isBatchItemApplicableForRune(b)) {
        b.useRune = !!enabled;
      }
    });
    localStorage.setItem('albion_batch_list', JSON.stringify(batchList.value));
  };

  const getBatchItemFocus = (b) => {
    if (!b) return { unitFocus: 0, subtotalFocus: 0, potentialSubtotalFocus: 0, isFocus: false, useRuneEnchant: false, effectiveCraftTier: '4.0', inner: 100, outer: 100, eff: 0, mutualSpecSum: 100 };
    const fullEq = equipments.value.find(e => e.api_id === b.api_id);
    const useRuneEnchant = isBatchItemUsingRune(b, fullEq);
    const effectiveCraftTier = useRuneEnchant ? (String(b.tier || '4.0').split('.')[0] + '.0') : (b.tier || '4.0');
    const { eff, inner, outer, mutualSpecSum } = specs.getItemFocusEfficiency(fullEq || b);
    const unitFocus = specs.getItemFocusCost(fullEq || b, effectiveCraftTier);
    const qty = b.qty || 1;
    const isFocus = b.costMode === 'focus';
    return {
      unitFocus,
      subtotalFocus: isFocus ? unitFocus * qty : 0,
      potentialSubtotalFocus: unitFocus * qty,
      isFocus,
      useRuneEnchant,
      effectiveCraftTier,
      inner,
      outer,
      eff,
      mutualSpecSum,
    };
  };

  const openDepthModal = (mat) => {
    selectedDepthMat.value = mat;
    showDepthModal.value = true;
  };

  const openMaterialDepthModal = async (mat, city = 'Caerleon', cityZh = '') => {
    const apiId = mat.api_id;
    const targetCity = city || 'Caerleon';
    const targetCityZh = cityZh || (targetCity === 'Caerleon' ? '紅城 (Caerleon)' : targetCity);
    const fallbackPrice = (targetCity === 'Caerleon') ? (mat.caerleon_price || mat.sell_min || 0) : (mat.refining_price || mat.price || 0);

    const matItem = {
      key: `${mat.mat_type}_${mat.tier}_${targetCity}`,
      mat_type: mat.mat_type,
      mat_name: mat.mat_name,
      tier: mat.tier,
      api_id: apiId,
      purchase_city: targetCity,
      purchase_city_zh: targetCityZh,
      unit_price: fallbackPrice,
      avg_unit_price: fallbackPrice,
      gross_qty: 100,
      actual_buy_qty: 100,
      available_qty: mat.available_qty || 0,
      is_sufficient: true,
      shortfall: 0,
      slippage_pct: 0,
      lowest_price: fallbackPrice,
      total_budget: 100 * fallbackPrice,
      consumed_orders: [],
      sell_orders: [],
      status: '查詢中...',
    };
    selectedDepthMat.value = matItem;
    showDepthModal.value = true;

    try {
      const res = await apiFetchMarketDepth({
        items: [{ api_id: apiId, needed_qty: 100, gross_qty: 100, fallback_price: fallbackPrice }],
        location: targetCity,
        server: serverKey.value || 'east',
        force_refresh: false,
      });
      if (res.ok) {
        const data = await res.json();
        if (data && data.depth && data.depth[apiId]) {
          const depth = data.depth[apiId];
          marketDepthMap.value[`${apiId}_${targetCity}`] = depth;
          selectedDepthMat.value = {
            ...matItem,
            available_qty: depth.available_qty,
            is_sufficient: depth.is_sufficient,
            shortfall: depth.shortfall,
            slippage_pct: depth.slippage_pct,
            avg_unit_price: depth.avg_unit_price,
            lowest_price: depth.lowest_price,
            total_budget: depth.total_cost,
            consumed_orders: depth.consumed_orders,
            sell_orders: depth.sell_orders,
            status: depth.status,
          };
        }
      }
    } catch (e) {
      console.error('Failed to fetch single depth:', e);
    }
  };

  const openGenericDepthModal = (apiId, displayName, tierLabel, city = 'Caerleon', cityZh = '', fallbackPrice = 0) => {
    return openMaterialDepthModal({
      api_id: apiId,
      mat_type: 'ITEM',
      mat_name: displayName,
      tier: tierLabel || '',
      caerleon_price: fallbackPrice || 0,
      refining_price: fallbackPrice || 0,
      price: fallbackPrice || 0,
      sell_min: fallbackPrice || 0,
      available_qty: 0,
    }, city, cityZh);
  };

  const getDigestionDays = (bItem) => {
    const fullEq = equipments.value.find(e => e.api_id === bItem.api_id);
    if (!fullEq || !fullEq.daily_avg_vol) return 1;
    const conservativeDaily = Math.max(1, fullEq.daily_avg_vol * 0.4);
    return Math.max(1, Math.ceil((bItem.qty || 1) / conservativeDaily));
  };

  const getDigestionClass = (bItem) => {
    const days = getDigestionDays(bItem);
    if (days <= 2) return 'text-emerald-400 font-bold';
    if (days <= 5) return 'text-amber-400';
    return 'text-rose-400';
  };

  const addToBatch = (item, qty = null) => {
    const unitProfit = radar.getItemProfit ? radar.getItemProfit(item) : 0;
    if (unitProfit <= 0) {
      copyTextWithFeedback('此裝備目前淨利 ≤ 0（虧損或無收單），不可加入批量清單', '虧損不可加入');
      return;
    }
    const addQty = (qty !== null && qty !== undefined) ? qty : (item.safe_batch_qty || 0);
    if (addQty <= 0) {
      copyTextWithFeedback('此裝備目前材料現貨缺料或無銷量 (0 件)，無法加入安全批量', '現貨缺料');
      return;
    }
    const craftCity = 'Caerleon';
    const existing = batchList.value.find(b => b.api_id === item.api_id && (b.craft_city === craftCity || !b.craft_city));
    if (existing) {
      existing.qty += addQty;
    } else {
      batchList.value.push({
        api_id: item.api_id,
        name: item.name,
        tier: item.tier,
        cat: item.cat,
        subcat: item.subcat,
        recipe: item.recipe,
        recipe_str: item.recipe_str,
        qty: addQty,
        costMode: costMode.value,
        craft_city: craftCity,
        craft_city_zh: '紅城 (Caerleon)',
        craft_city_icon: '🦹',
        is_royal: false,
        useRune: null,
        selected: true,
      });
    }
    copyTextWithFeedback(`已加入紅城批量清單 (+${addQty}件)`, item.name);
  };

  const addToBatchFromRoyal = (item, qty = null) => {
    const royalProfit = (royal && royal.getRoyalItemProfit) ? royal.getRoyalItemProfit(item) : (item.royal_profit_no_focus || 0);
    if (royalProfit <= 0) {
      copyTextWithFeedback('此裝備目前皇家淨利 ≤ 0（虧損或無收單），不可加入批量清單', '虧損不可加入');
      return;
    }
    const fallbackSafe = item.royal_safe_batch_qty !== undefined ? item.royal_safe_batch_qty : (item.safe_batch_qty || 0);
    const addQty = (qty !== null && qty !== undefined) ? qty : fallbackSafe;
    if (addQty <= 0) {
      copyTextWithFeedback('產地目前材料現貨缺料或無銷量 (0 件)，無法加入安全批量', '現貨缺料');
      return;
    }
    const craftCity = item.royal_city || 'Thetford';
    const craftCityZh = item.royal_city_zh || '皇家產地城';
    const craftCityIcon = item.royal_city_icon || '🏰';
    const curSellChannel = state.royalSellChannel ? state.royalSellChannel.value : 'black_market';
    const existing = batchList.value.find(b => b.api_id === item.api_id && b.craft_city === craftCity && (b.sellChannel || 'black_market') === curSellChannel);
    if (existing) {
      existing.qty += addQty;
    } else {
      batchList.value.push({
        api_id: item.api_id,
        name: item.name,
        tier: item.tier,
        cat: item.cat,
        subcat: item.subcat,
        recipe: item.recipe,
        recipe_str: item.recipe_str,
        qty: addQty,
        costMode: costMode.value,
        craft_city: craftCity,
        craft_city_zh: craftCityZh,
        craft_city_icon: craftCityIcon,
        is_royal: true,
        sellChannel: curSellChannel,
        useRune: null,
        selected: true,
      });
    }
    const chTag = curSellChannel === 'emv_discount' ? `EMV ${state.royalEmvDiscountPct.value}%折賣` : '黑市出貨';
    copyTextWithFeedback(`已加入 [${craftCityZh}·${chTag}] 批量清單 (+${addQty}件)`, item.name);
  };

  const removeFromBatch = (index) => {
    batchList.value.splice(index, 1);
  };

  const updateBatchQty = (index, delta) => {
    const item = batchList.value[index];
    if (!item) return;
    item.qty = Math.max(1, (item.qty || 1) + delta);
  };

  const clearBatch = () => {
    if (confirm('確定清空所有待製作裝備？')) {
      batchList.value = [];
      marketDepthMap.value = {};
      selectedDepthMat.value = null;
      showDepthModal.value = false;
    }
  };

  const batchDetails = computed(() => {
    const matMap = {};
    const journalSummary = {};
    let totalRevenue = 0;
    let totalStationFee = 0;
    let totalNetCost = 0;
    let totalPieces = 0;
    let totalFocusCost = 0;
    let totalPotentialFocusCost = 0;
    let focusPiecesCount = 0;
    const instantSellCount = 0;
    let orderSellCount = 0;
    const estInstantRev = 0;
    let estOrderRev = 0;
    const orderFeeFactor = 1.0 - ((instantTaxPct.value + orderFeePct.value) / 100.0);

    const activeBatchItems = batchList.value.filter(b => b.selected !== false);
    activeBatchItems.forEach(bItem => {
      const fullEq = equipments.value.find(e => e.api_id === bItem.api_id);
      if (!fullEq) return;

      const isFocus = bItem.costMode === 'focus';
      const isRoyal = bItem.is_royal || (bItem.craft_city && bItem.craft_city !== 'Caerleon');

      let rrr = 0.152;
      if (isRoyal) {
        rrr = isFocus ? (fullEq.royal_rrr_focus || 0.479) : (fullEq.royal_rrr_no_focus || 0.248);
      } else {
        rrr = getItemRrr(fullEq, isFocus);
      }

      const unitStationFee = isRoyal ? 0 : getItemStationFee(fullEq);
      const qty = bItem.qty || 1;
      totalPieces += qty;
      const itemStationFee = unitStationFee * qty;
      totalStationFee += itemStationFee;

      const fInfo = getBatchItemFocus(bItem);
      totalFocusCost += fInfo.subtotalFocus;
      totalPotentialFocusCost += fInfo.potentialSubtotalFocus;
      if (fInfo.isFocus) focusPiecesCount += qty;

      orderSellCount += qty;
      let itemOrdRev = 0;
      if (isRoyal && bItem.sellChannel === 'emv_discount' && royal && royal.getRoyalEffectiveSellPrice) {
        const emvSell = royal.getRoyalEffectiveSellPrice(fullEq);
        const emvFeeFactor = 1.0 - ((royal.getRoyalEffectiveTaxPct ? royal.getRoyalEffectiveTaxPct() : 0) / 100.0);
        itemOrdRev = Math.round(emvSell * emvFeeFactor) * qty;
      } else {
        const ordP = fullEq.order_sell_price || Math.max(fullEq.instant_sell_price || 0, fullEq.common_7d_avg || 0);
        itemOrdRev = Math.round(ordP * orderFeeFactor) * qty;
      }
      estOrderRev += itemOrdRev;
      totalRevenue += itemOrdRev;

      const useRuneEnchant = isBatchItemUsingRune(bItem, fullEq);
      const effectiveCraftTier = useRuneEnchant ? (fullEq.tier.split('.')[0] + '.0') : fullEq.tier;

      if (fullEq.journal) {
        const jName = fullEq.journal.journal_name;
        const singleFilled = getBatchItemJournalsFilled(fullEq, useRuneEnchant);
        const jFilled = singleFilled * qty;
        journalSummary[jName] = (journalSummary[jName] || 0) + jFilled;
      }

      if (fullEq.recipe && Object.keys(fullEq.recipe).length > 0) {
        for (const [matType, countPerPiece] of Object.entries(fullEq.recipe)) {
          const matInfo = materials.value.find(m => m.mat_type === matType && m.tier === effectiveCraftTier);
          const apiId = matInfo ? matInfo.api_id : getMaterialApiId(matType, effectiveCraftTier);
          const matFriendlyName = (matInfo && matInfo.mat_name) ? matInfo.mat_name : (MAT_NAME_MAP[matType] || matType);

          let purchaseCity = 'Caerleon';
          let purchaseCityZh = '紅城 (Caerleon)';
          let unitPrice = matInfo ? (matInfo.caerleon_price || matInfo.price || 0) : 0;

          if (isRoyal) {
            purchaseCity = matInfo?.refining_city || 'Caerleon';
            purchaseCityZh = matInfo?.refining_city_zh || '產地城';
            unitPrice = (matInfo && matInfo.refining_price > 0) ? matInfo.refining_price : (matInfo ? matInfo.price : 0);
          }

          const key = `${matType}_${effectiveCraftTier}_${purchaseCity}`;
          if (!matMap[key]) {
            matMap[key] = {
              key,
              mat_type: matType,
              mat_name: matFriendlyName,
              tier: effectiveCraftTier,
              api_id: apiId,
              purchase_city: purchaseCity,
              purchase_city_zh: purchaseCityZh,
              unit_price: unitPrice,
              base_sell_min: matInfo ? matInfo.sell_min : 0,
              gross_qty: 0,
              net_qty: 0,
              raw_net_float: 0,
              return_qty: 0,
              laborer_qty: 0,
              exact_buy_qty: 0,
              est_leftover_qty: 0,
              actual_buy_qty: 0,
              item_count: 0,
              min_per_piece: countPerPiece,
              max_per_piece: countPerPiece,
              single_per_piece: countPerPiece,
              single_qty: qty,
              single_rrr: rrr,
              total_budget: 0,
            };
          }
          const gross = countPerPiece * qty;
          const entry = matMap[key];
          entry.gross_qty += gross;
          entry.raw_net_float += gross * (1.0 - rrr);
          entry.item_count += 1;
          entry.min_per_piece = Math.min(entry.min_per_piece, countPerPiece);
          entry.max_per_piece = Math.max(entry.max_per_piece, countPerPiece);
        }

        if (useRuneEnchant) {
          const baseTierNum = fullEq.tier.split('.')[0];
          const runeTier = `T${baseTierNum}`;
          const runeId = `${runeTier}_RUNE`;
          const runeCount = (fullEq.rune_enchant.rune_count || (Object.values(fullEq.recipe).reduce((a, b) => a + b, 0) * 12)) * qty;
          const runeUnitPrice = fullEq.rune_enchant.rune_price || getEffectiveRunePrice(runeTier);
          const runeKey = `RUNE_${runeId}_Caerleon`;

          if (!matMap[runeKey]) {
            matMap[runeKey] = {
              key: runeKey,
              mat_type: 'RUNE',
              mat_name: `${runeTier} 符石 (工坊附魔)`,
              tier: runeTier,
              api_id: runeId,
              purchase_city: 'Caerleon',
              purchase_city_zh: '紅城 (Caerleon)',
              unit_price: runeUnitPrice,
              base_sell_min: runeUnitPrice,
              gross_qty: 0,
              net_qty: 0,
              raw_net_float: 0,
              return_qty: 0,
              laborer_qty: 0,
              exact_buy_qty: 0,
              est_leftover_qty: 0,
              actual_buy_qty: 0,
              item_count: 1,
              total_budget: 0,
              is_rune: true,
            };
          }
          matMap[runeKey].gross_qty += runeCount;
          matMap[runeKey].net_qty += runeCount;
          matMap[runeKey].raw_net_float += runeCount;
        }

        if (fullEq.is_artifact && fullEq.artifact_api_id) {
          const artApiId = fullEq.artifact_api_id;
          const artCity = isRoyal ? (fullEq.artifact_royal_city || 'Fort Sterling') : 'Caerleon';
          const artCityZh = isRoyal ? (fullEq.artifact_royal_city_zh || artCity) : '紅城 (Caerleon)';
          const artUnitPrice = isRoyal ? (fullEq.artifact_royal_price || 0) : (fullEq.artifact_caerleon_price || 0);
          const artTierLabel = `T${String(fullEq.tier).split('.')[0]}`;
          const artKey = `ART_${artApiId}_${artCity}`;
          if (!matMap[artKey]) {
            matMap[artKey] = {
              key: artKey,
              mat_type: 'ARTIFACT',
              mat_name: `✨ ${fullEq.artifact_name || artApiId} (神器・0%返還)`,
              tier: artTierLabel,
              api_id: artApiId,
              purchase_city: artCity,
              purchase_city_zh: artCityZh,
              unit_price: artUnitPrice,
              base_sell_min: artUnitPrice,
              gross_qty: 0,
              net_qty: 0,
              raw_net_float: 0,
              return_qty: 0,
              laborer_qty: 0,
              exact_buy_qty: 0,
              est_leftover_qty: 0,
              actual_buy_qty: 0,
              item_count: 1,
              total_budget: 0,
              is_rune: true,
              is_artifact: true,
            };
          }
          matMap[artKey].gross_qty += qty;
          matMap[artKey].net_qty += qty;
          matMap[artKey].raw_net_float += qty;
        }
      }
    });

    const matList = Object.values(matMap);
    matList.forEach(m => {
      m.exact_buy_qty = computeExactPoolBuyQty(m);
      m.net_qty = m.exact_buy_qty;
      m.return_qty = Math.max(0, m.gross_qty - m.exact_buy_qty);
      m.actual_buy_qty = Math.max(0, m.exact_buy_qty - (batchDeductLaborer.value ? (m.laborer_qty || 0) : 0));
      m.est_leftover_qty = m.is_rune ? 0 : Math.max(0, m.exact_buy_qty - Math.round(m.raw_net_float));

      const depthKey = `${m.api_id}_${m.purchase_city}`;
      const depth = (enableMarketDepth.value && m.api_id)
        ? (marketDepthMap.value[depthKey] || (m.purchase_city === 'Caerleon' ? marketDepthMap.value[`${m.api_id}_Caerleon`] : null))
        : null;
      if (m.is_rune) {
        m.is_depth_loaded = true;
        m.available_qty = (depth && depth.available_qty) || m.actual_buy_qty;
        m.is_sufficient = true;
        m.gross_sufficient = true;
        m.shortfall = 0;
        m.slippage_pct = 0;
        m.avg_unit_price = m.base_sell_min || m.unit_price;
        m.lowest_price = m.avg_unit_price;
        m.depth_total_cost = m.actual_buy_qty * m.avg_unit_price;
        m.total_budget = m.depth_total_cost;
        m.consumed_orders = [];
        m.sell_orders = (depth && depth.sell_orders) || [];
        m.status = '充足 (買單掛單收購)';
        m.is_buy_order_mode = true;
      } else if (depth) {
        m.depth = depth;
        m.is_depth_loaded = true;
        m.available_qty = depth.available_qty || 0;
        m.is_sufficient = depth.is_sufficient;
        m.gross_sufficient = depth.gross_sufficient;
        m.shortfall = depth.shortfall || 0;
        m.slippage_pct = depth.slippage_pct || 0;
        m.avg_unit_price = depth.avg_unit_price || m.unit_price;
        m.depth_total_cost = depth.total_cost || (m.actual_buy_qty * m.unit_price);
        m.lowest_price = depth.lowest_price || m.unit_price;
        m.consumed_orders = depth.consumed_orders || [];
        m.sell_orders = depth.sell_orders || [];
        m.status = depth.status;

        m.unit_price = depth.avg_unit_price;
        m.total_budget = depth.total_cost;
      } else {
        m.is_depth_loaded = false;
        m.available_qty = 0;
        m.is_sufficient = true;
        m.gross_sufficient = true;
        m.shortfall = 0;
        m.slippage_pct = 0;
        m.consumed_orders = [];
        m.sell_orders = [];
        m.total_budget = m.actual_buy_qty * m.unit_price;
      }

      m.required = m.gross_qty;
      m.returned = m.return_qty;
      m.laborer_deduct = m.laborer_qty || 0;
      m.net_required = m.actual_buy_qty;
      m.total_cost = m.total_budget;

      totalNetCost += m.total_budget;
    });

    matList.sort((a, b) => (a.purchase_city_zh || '').localeCompare(b.purchase_city_zh || '') || a.tier.localeCompare(b.tier) || a.mat_name.localeCompare(b.mat_name));

    const materialsByCity = {};
    matList.forEach(m => {
      const cName = m.purchase_city_zh || '採購城市';
      if (!materialsByCity[cName]) materialsByCity[cName] = [];
      materialsByCity[cName].push(m);
    });

    const journalList = Object.entries(journalSummary).map(([name, count]) => ({
      name,
      count: Math.ceil(count),
      raw_count: count.toFixed(1),
    }));

    let t6HunterJournalsRaw = 0;
    for (const [name, count] of Object.entries(journalSummary)) {
      if (name.includes('T6') && name.includes('獵人')) {
        t6HunterJournalsRaw += count;
      }
    }

    let t6HunterJournalsCount = 0;
    let totalJournalBenefit = 0;
    let islandLaborerBenefit = 0;
    let surplusJournalCash = 0;

    if (journalSubsidyMode.value !== 'off') {
      t6HunterJournalsCount = t6HunterJournalsRaw;
      for (const [name, count] of Object.entries(journalSummary)) {
        if (!(name.includes('T6') && name.includes('獵人'))) {
          const sampleEq = equipments.value.find(e => e.journal && e.journal.journal_name === name);
          const unitNet = sampleEq && sampleEq.journal ? sampleEq.journal.unit_net_journal : 3500;
          surplusJournalCash += Math.round(count * unitNet);
        }
      }

      if (t6HunterJournalsCount > 0) {
        const sampleT6Hunter = equipments.value.find(e => e.cat === '獵人小屋' && e.tier && e.tier.startsWith('6.') && e.journal);
        const t6UnitNet = sampleT6Hunter && sampleT6Hunter.journal ? sampleT6Hunter.journal.unit_net_journal : 18500;
        const fedToLaborers = Math.min(15, Math.floor(t6HunterJournalsCount));
        islandLaborerBenefit = Math.round(fedToLaborers * (250000 / 15.0));
        const surplusT6 = Math.max(0, t6HunterJournalsCount - fedToLaborers);
        surplusJournalCash += Math.round(surplusT6 * t6UnitNet);
      }

      totalJournalBenefit = islandLaborerBenefit + surplusJournalCash;
    }

    const totalCost = (batchSourceMode.value === 'buy' ? totalNetCost : 0) + (enableStationFee.value ? totalStationFee : 0);
    const netProfit = totalRevenue - totalCost + (journalSubsidyMode.value !== 'off' ? totalJournalBenefit : 0);
    const roi = totalCost > 0 ? (netProfit / totalCost * 100).toFixed(1) : '0.0';

    return {
      materials: matList,
      materialsByCity,
      journals: journalList,
      laborerReturns: [],
      t6HunterJournalsCount: t6HunterJournalsCount.toFixed(1),
      t6HunterJournalsRaw: Number(t6HunterJournalsRaw.toFixed(1)),
      islandLaborerBenefit,
      surplusJournalCash,
      totalJournalBenefit,
      totalRevenue,
      totalStationFee,
      totalNetCost,
      totalCost,
      netProfit,
      roi,
      totalPieces,
      totalFocusCost,
      totalPotentialFocusCost,
      focusPiecesCount,
      avgFocusPerPiece: focusPiecesCount > 0 ? Math.round(totalFocusCost / focusPiecesCount) : 0,
      dailyFocusPct: (totalFocusCost / 10000 * 100).toFixed(1),
      focusDaysNeeded: (totalFocusCost / 10000).toFixed(2),
      instantSellCount,
      orderSellCount,
      estInstantRev,
      estOrderRev,
    };
  });

  const fetchBatchMarketDepth = async (force = false) => {
    if (batchList.value.length === 0) {
      marketDepthMap.value = {};
      return;
    }

    const cityMatNeeds = {};
    const activeBatchItems = batchList.value.filter(b => b.selected !== false);
    activeBatchItems.forEach(bItem => {
      const fullEq = equipments.value.find(e => e.api_id === bItem.api_id);
      if (!fullEq || !fullEq.recipe) return;
      const isRoyal = bItem.is_royal || (bItem.craft_city && bItem.craft_city !== 'Caerleon');
      const isFocus = bItem.costMode === 'focus';
      const rrr = isRoyal
        ? (isFocus ? (fullEq.royal_rrr_focus || 0.479) : (fullEq.royal_rrr_no_focus || 0.248))
        : getItemRrr(fullEq, isFocus);
      const qty = bItem.qty || 1;

      const useRuneEnchant = isBatchItemUsingRune(bItem, fullEq);
      const effectiveCraftTier = useRuneEnchant ? (fullEq.tier.split('.')[0] + '.0') : fullEq.tier;

      for (const [matType, countPerPiece] of Object.entries(fullEq.recipe)) {
        const matInfo = materials.value.find(m => m.mat_type === matType && m.tier === effectiveCraftTier);
        const apiId = matInfo ? matInfo.api_id : getMaterialApiId(matType, effectiveCraftTier);
        const pCity = isRoyal ? (matInfo?.refining_city || 'Caerleon') : 'Caerleon';

        if (!cityMatNeeds[pCity]) cityMatNeeds[pCity] = {};
        if (!cityMatNeeds[pCity][apiId]) {
          cityMatNeeds[pCity][apiId] = {
            api_id: apiId,
            mat_type: matType,
            tier: effectiveCraftTier,
            gross_qty: 0,
            raw_net_float: 0,
            item_count: 0,
            min_per_piece: countPerPiece,
            max_per_piece: countPerPiece,
            single_per_piece: countPerPiece,
            single_qty: qty,
            single_rrr: rrr,
            is_rune: false,
            fallback_price: isRoyal ? (matInfo?.refining_price || matInfo?.price || 0) : (matInfo?.caerleon_price || matInfo?.price || 0),
          };
        }
        const gross = countPerPiece * qty;
        const entry = cityMatNeeds[pCity][apiId];
        entry.gross_qty += gross;
        entry.raw_net_float += gross * (1.0 - rrr);
        entry.item_count += 1;
        entry.min_per_piece = Math.min(entry.min_per_piece, countPerPiece);
        entry.max_per_piece = Math.max(entry.max_per_piece, countPerPiece);
      }

      if (useRuneEnchant) {
        const baseTierNum = fullEq.tier.split('.')[0];
        const runeTier = `T${baseTierNum}`;
        const runeId = `${runeTier}_RUNE`;
        const runeCount = (fullEq.rune_enchant.rune_count || (Object.values(fullEq.recipe).reduce((a, b) => a + b, 0) * 12)) * qty;
        const runeUnitPrice = fullEq.rune_enchant.rune_price || getEffectiveRunePrice(runeTier);

        if (!cityMatNeeds['Caerleon']) cityMatNeeds['Caerleon'] = {};
        if (!cityMatNeeds['Caerleon'][runeId]) {
          cityMatNeeds['Caerleon'][runeId] = {
            api_id: runeId,
            mat_type: 'RUNE',
            tier: runeTier,
            gross_qty: 0,
            raw_net_float: 0,
            item_count: 1,
            is_rune: true,
            fallback_price: runeUnitPrice,
          };
        }
        cityMatNeeds['Caerleon'][runeId].gross_qty += runeCount;
        cityMatNeeds['Caerleon'][runeId].raw_net_float += runeCount;
      }
    });

    isFetchingDepth.value = true;
    try {
      for (const [pCity, matNeeds] of Object.entries(cityMatNeeds)) {
        const itemsPayload = Object.values(matNeeds).map(item => ({
          api_id: item.api_id,
          needed_qty: Math.max(1, computeExactPoolBuyQty(item)),
          gross_qty: item.gross_qty,
          fallback_price: item.fallback_price,
        }));
        if (itemsPayload.length === 0) continue;

        const res = await apiFetchMarketDepth({
          items: itemsPayload,
          location: pCity,
          server: serverKey.value || 'east',
          force_refresh: force,
        });
        if (res.ok) {
          const data = await res.json();
          if (data && data.depth) {
            for (const [apiId, depthData] of Object.entries(data.depth)) {
              marketDepthMap.value[`${apiId}_${pCity}`] = depthData;
            }
          }
        }
      }
      lastDepthFetchTime.value = new Date().toLocaleTimeString();
      if (showDepthModal.value && selectedDepthMat.value) {
        const updated = batchDetails.value.materials.find(
          m => m.key === selectedDepthMat.value.key ||
               (m.api_id === selectedDepthMat.value.api_id && m.purchase_city === selectedDepthMat.value.purchase_city)
        );
        if (updated) selectedDepthMat.value = updated;
      }
    } catch (err) {
      console.error('Failed to fetch market depth:', err);
    } finally {
      isFetchingDepth.value = false;
    }
  };

  const copyShoppingList = () => {
    const activeBatch = batchList.value.filter(b => b.selected !== false);
    if (activeBatch.length === 0) { alert('請至少勾選一款待製作裝備！'); return; }
    const bd = batchDetails.value;
    let text = `【阿爾比恩 批量採購與製造清單 (掛單制)】\n`;
    text += `出貨模式: 批量掛單制 (手續費 6.5%)\n`;
    text += `製造裝備項目 (${batchList.value.length} 款，共 ${bd.totalPieces} 件):\n`;
    activeBatch.forEach(b => {
      const rInfo = getBatchItemRuneInfo(b);
      const enchantNote = rInfo
        ? (rInfo.useRune
          ? ` - ✨使用符石附魔 (省${formatNumber(rInfo.diffSilver)}銀/件)`
          : ` - ⚒️直搓.1不使用符石`)
        : '';
      const fInfo = getBatchItemFocus(b);
      const focusNote = b.costMode === 'focus' ? `, 耗專注 ${formatNumber(fInfo.unitFocus)}/件 (共 ${formatNumber(fInfo.subtotalFocus)} 點)` : '';
      text += `  • ${b.name} x ${b.qty} 件 [${b.craft_city_zh || '紅城'}, ${b.costMode === 'focus' ? '下專注' : '無專注'}${focusNote}${enchantNote}]\n`;
    });

    if (bd.journals.length > 0) {
      text += `\n📜 隨身需備空白日誌:\n`;
      bd.journals.forEach(j => {
        text += `  • ${j.name}: 需攜帶 ${j.count} 本 (實耗約 ${j.raw_count} 本)\n`;
      });
    }

    if (bd.laborerReturns.length > 0) {
      text += `\n🏝️ 紅城島工人產出抵扣:\n`;
      bd.laborerReturns.forEach(lr => {
        text += `  • T${lr.tier} ${lr.mat_name}: 約 ${lr.count} 個 (估值 ~${formatNumber(lr.est_value)} 銀)\n`;
      });
    }

    text += `\n📦 原料採購清單 (依採購城市分組):\n`;
    for (const [cityName, mats] of Object.entries(bd.materialsByCity || {})) {
      const cityBudget = mats.reduce((s, m) => s + (m.total_budget || 0), 0);
      text += `\n📍【${cityName} 採購】(預算小計: ${formatNumber(cityBudget)} 銀):\n`;
      mats.forEach(m => {
        const labNote = (batchDeductLaborer.value && m.laborer_qty > 0) ? ` (已抵工人 ${m.laborer_qty} 件)` : '';
        const slipNote = (m.slippage_pct > 0) ? ` (+${m.slippage_pct}%滑價)` : '';
        text += `  • T${m.tier} ${m.mat_name}: 精準實購 ${m.actual_buy_qty} 件${labNote} (預估結餘 ~${m.est_leftover_qty || 0} 件, 總耗料 ${m.gross_qty}, 返還循環 ${m.return_qty}) | 單價 ${formatNumber(m.unit_price)} 銀${slipNote} | 預算 ${formatNumber(m.total_budget)} 銀\n`;
      });
    }

    text += `\n💰 預估財務總覽:\n`;
    if (batchSourceMode.value === 'buy') {
      text += `  • 原料總採購預算: ${formatNumber(bd.totalNetCost)} 銀幣\n`;
    } else {
      text += `  • 原料模式: 自備/採集 (成本 0)\n`;
    }
    if (enableStationFee.value) {
      text += `  • 城市工坊店稅: ${formatNumber(bd.totalStationFee)} 銀幣\n`;
    }
    text += `  • 總計專注消耗: ${formatNumber(bd.totalFocusCost)} 點 (約 ${bd.dailyFocusPct}% 日回復量 / ${bd.focusDaysNeeded} 天份)\n`;
    text += `  • 預估黑市總營收: ${formatNumber(bd.totalRevenue)} 銀幣\n`;
    text += `  • 預估總淨利: ${bd.netProfit >= 0 ? '+' : ''}${formatNumber(bd.netProfit)} 銀幣 (ROI: ${bd.roi}%)\n`;
    text += `生成時間: ${new Date().toLocaleString()}`;

    navigator.clipboard.writeText(text).then(() => {
      copyTextWithFeedback('採購清單已成功複製到剪貼簿！可直接貼至遊戲內或筆記。', '複製成功');
    }).catch(() => {
      prompt('請手動複製以下採購清單：', text);
    });
  };

  const exportBatchExpenseToLedger = async () => {
    const activeBatch = batchList.value.filter(b => b.selected !== false);
    if (activeBatch.length === 0) { alert('請至少勾選一款待製作裝備！'); return; }
    const bd = batchDetails.value;
    if (!confirm(`【階段一：材料支出記帳】\n確認將材料採購成本與工坊店稅共計 ${formatNumber(bd.totalCost)} 銀幣記入「記帳本 (支出)」？`)) return;

    try {
      await apiAddLedger({
        date: new Date().toISOString().split('T')[0],
        type: '支出',
        tier: '批量',
        name: `批量製造 ${batchList.value.length} 款裝備 (原料+店稅)`,
        quality: '一般',
        qty: 1,
        price: bd.totalCost,
        fee: 0,
      });
      await ledger.loadLedgerData();
      copyTextWithFeedback('材料支出已成功記入記帳本！', '記帳成功');
    } catch (e) {
      alert('寫入記帳本失敗: ' + e.message);
    }
  };

  const exportBatchRevenueToLedger = async () => {
    const activeBatch = batchList.value.filter(b => b.selected !== false);
    if (activeBatch.length === 0) { alert('請至少勾選一款待製作裝備！'); return; }
    const bd = batchDetails.value;
    const userVal = prompt(`【階段二：黑市出貨收入確認】\n請確認實際售出之黑市總營收 (預估為 ${formatNumber(bd.totalRevenue)} 銀幣)：`, String(bd.totalRevenue));
    if (userVal === null) return;
    const rev = parseInt(userVal, 10) || bd.totalRevenue;

    try {
      await apiAddLedger({
        date: new Date().toISOString().split('T')[0],
        type: '收入',
        sell_mode: sellMode.value === 'order' ? 'order' : 'instant',
        mode: sellMode.value === 'order' ? '掛單賣出' : '直接賣出',
        tier: '批量',
        name: `黑市出貨 ${batchList.value.length} 款裝備 (實收營業額)`,
        quality: '一般',
        qty: 1,
        price: rev,
        fee: 0,
      });
      await ledger.loadLedgerData();
      copyTextWithFeedback('黑市出貨收入已成功記入記帳本！', '記帳成功');
    } catch (e) {
      alert('寫入記帳本失敗: ' + e.message);
    }
  };

  const exportBatchToLedger = exportBatchExpenseToLedger;

  watch(
    () => batchList.value,
    () => {
      localStorage.setItem('albion_batch_list', JSON.stringify(batchList.value));
      if (batchSourceMode.value === 'buy' && batchList.value.length > 0) {
        clearTimeout(depthFetchDebounceTimer);
        depthFetchDebounceTimer = setTimeout(() => {
          fetchBatchMarketDepth();
        }, 600);
      }
    },
    { deep: true }
  );

  watch(
    () => batchSourceMode.value,
    (newMode) => {
      if (newMode === 'buy' && batchList.value.length > 0 && Object.keys(marketDepthMap.value).length === 0) {
        fetchBatchMarketDepth();
      }
    }
  );

  return {
    isAllBatchSelected,
    selectedBatchCount,
    toggleSelectAllBatch,
    isBatchItemUsingRune,
    getBatchItemProfit,
    getBatchItemRuneInfo,
    getBatchItemRuneEnchant,
    toggleBatchItemRune,
    hasBatchRuneItems,
    isAllBatchRuneEnabled,
    toggleAllBatchRunes,
    getBatchItemFocus,
    openDepthModal,
    openMaterialDepthModal,
    openGenericDepthModal,
    fetchBatchMarketDepth,
    getDigestionDays,
    getDigestionClass,
    addToBatch,
    addToBatchFromRoyal,
    removeFromBatch,
    updateBatchQty,
    clearBatch,
    batchDetails,
    copyShoppingList,
    exportBatchExpenseToLedger,
    exportBatchRevenueToLedger,
    exportBatchToLedger,
  };
}
