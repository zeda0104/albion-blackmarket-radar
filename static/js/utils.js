// 純工具函式與業務常數（無狀態、無外部依賴）

export const workshopOptions = [
  { label: '全部', value: 'all' },
  { label: '🏹 獵人小屋', value: '獵人小屋' },
  { label: '🔮 法師之塔', value: '法師之塔' },
  { label: '⚔️ 鐵匠鋪', value: '戰士鐵匠鋪' },
  { label: '🎒 工匠/配件', value: '工匠' },
];

export const tierOptions = [
  '4.0', '4.1', '4.2', '4.3',
  '5.0', '5.1', '5.2', '5.3',
  '6.0', '6.1', '6.2', '6.3',
  '7.0', '7.1', '7.2', '7.3',
  '8.0', '8.1', '8.2', '8.3',
];

export const allTiers = [
  'T4.0', 'T4.1', 'T4.2', 'T4.3',
  'T5.0', 'T5.1', 'T5.2', 'T5.3',
  'T6.0', 'T6.1', 'T6.2', 'T6.3',
  'T7.0', 'T7.1', 'T7.2', 'T7.3',
  'T8.0', 'T8.1', 'T8.2', 'T8.3', 'T8.4',
];

export const royalCityOptions = [
  { id: 'all', name: '全部城市', icon: '🌐', color: 'gray' },
  { id: 'Fort Sterling', name: '白城 Fort Sterling', icon: '🏰', subcats: '鎚 / 長矛 / 神聖杖 / 板頭 / 布袍', color: 'sky' },
  { id: 'Lymhurst', name: '綠城 Lymhurst', icon: '🌲', subcats: '弓箭 / 劍 / 祕術杖 / 皮兜帽 / 皮鞋', color: 'emerald' },
  { id: 'Bridgewatch', name: '黃城 Bridgewatch', icon: '🏜️', subcats: '十字弓 / 匕首 / 詛咒杖 / 板護甲 / 布便鞋', color: 'amber' },
  { id: 'Martlock', name: '藍城 Martlock', icon: '🛡️', subcats: '斧 / 鐵頭棍 / 寒冰杖 / 板長靴 / 副手', color: 'blue' },
  { id: 'Thetford', name: '紫城 Thetford', icon: '🔮', subcats: '錘矛 / 自然杖 / 火焰杖 / 皮外套 / 布風帽', color: 'purple' },
  { id: 'Caerleon', name: '紅城 Caerleon', icon: '👑', subcats: '戰拳 / 配件背包披風', color: 'red' },
];

export const MAT_NAME_MAP = {
  PLANKS: '木材',
  LEATHER: '皮革',
  METALBAR: '金屬條',
  CLOTH: '布料',
  STONEBLOCK: '石磚',
};

// 官方裝備製造每材料基礎專注點數表 (依等效階級 Teq = Tier + Enchantment)
export const CRAFTING_BASE_FOCUS_PER_MAT = {
  4: 53.625, 5: 93.75, 6: 164.125, 7: 287.25, 8: 502.625,
  9: 879.625, 10: 1539.375, 11: 2693.875, 12: 4714.375,
};

// 跨城材料行情時效性精算 (動態計算至幾小時前 / 幾天前)
export const formatMaterialAge = (dateStr) => {
  if (!dateStr || String(dateStr).startsWith('0001')) {
    return { badge: '無記錄', level: 'unknown', hours: 999, days: 999 };
  }
  try {
    // AODP API 回傳的是無時區後綴的 UTC 時間，需補上 'Z' 避免被瀏覽器誤判為本地時間 (UTC+8 造成 8 小時誤差)
    let normalized = String(dateStr).trim().replace(' ', 'T');
    if (!/[zZ]|[+-]\d{2}:?\d{2}$/.test(normalized)) {
      normalized += 'Z';
    }
    const dt = new Date(normalized);
    const now = Date.now();
    const diffMs = now - dt.getTime();
    if (isNaN(diffMs)) return { badge: '無記錄', level: 'unknown', hours: 999, days: 999 };
    const hours = Math.max(0, diffMs / (1000 * 3600));
    const days = Math.round(hours / 24);
    if (hours <= 1.0) {
      return { badge: '⚡ 1小時內', level: 'fresh', hours: Math.round(hours * 10) / 10, days: 0 };
    } else if (hours <= 24.0) {
      return { badge: `🕒 ${Math.round(hours)}小時前`, level: 'recent', hours: Math.round(hours), days: 0 };
    } else if (hours <= 72.0) {
      return { badge: `⚠️ ${Math.max(1, days)}天前`, level: 'stale', hours: Math.round(hours), days: Math.max(1, days) };
    } else {
      return { badge: `🚨 ${Math.max(1, days)}天前 (需更新)`, level: 'expired', hours: Math.round(hours), days: Math.max(1, days) };
    }
  } catch (e) {
    return { badge: '無記錄', level: 'unknown', hours: 999, days: 999 };
  }
};

export const formatNumber = (num) => {
  if (num === null || num === undefined || isNaN(num)) return '0';
  return Number(num).toLocaleString();
};

export const formatTime = (ts) => {
  if (!ts) return '';
  return new Date(ts * 1000).toLocaleTimeString();
};

export const getPriceAgeBadgeClass = (level) => {
  if (level === 'fresh') return 'bg-emerald-950 text-emerald-300 border border-emerald-800';
  if (level === 'recent') return 'bg-sky-950 text-sky-300 border border-sky-800';
  if (level === 'stale') return 'bg-rose-950 text-rose-300 border border-rose-800 animate-pulse';
  return 'bg-gray-800 text-gray-400 border border-gray-700';
};

export const getBubbleBadgeClass = (risk) => {
  if (risk === 'high_risk') return 'bg-rose-950 text-rose-300 border border-rose-800 shadow-sm animate-pulse';
  if (risk === 'trough') return 'bg-indigo-950 text-indigo-300 border border-indigo-800';
  if (risk === 'stable') return 'bg-emerald-950/60 text-emerald-400 border border-emerald-800/60';
  return 'bg-gray-800 text-gray-400 border border-gray-700';
};

export const getLiquidityBadgeClass = (rating) => {
  if (rating === '高流通') return 'bg-emerald-950 text-emerald-300 border border-emerald-800';
  if (rating === '中流通') return 'bg-amber-950 text-amber-300 border border-amber-800';
  return 'bg-gray-800 text-gray-400 border border-gray-700';
};

export const getCityBadgeClass = (cityId) => {
  if (cityId === 'Fort Sterling') return 'bg-sky-950 text-sky-300 border-sky-700/60';
  if (cityId === 'Lymhurst') return 'bg-emerald-950 text-emerald-300 border-emerald-700/60';
  if (cityId === 'Bridgewatch') return 'bg-amber-950 text-amber-300 border-amber-700/60';
  if (cityId === 'Martlock') return 'bg-blue-950 text-blue-300 border-blue-700/60';
  if (cityId === 'Thetford') return 'bg-purple-950 text-purple-300 border-purple-700/60';
  return 'bg-red-950 text-red-300 border-red-700/60';
};

export const getTierBadgeClass = (tier) => {
  if (!tier) return 'bg-gray-800 text-gray-300';
  const cleanTier = tier.toString().startsWith('T') ? tier.toString().slice(1) : tier.toString();
  if (cleanTier.startsWith('4')) return 'bg-sky-950 text-sky-400 border border-sky-800';
  if (cleanTier.startsWith('5')) return 'bg-red-950 text-red-400 border border-red-800';
  if (cleanTier.startsWith('6')) return 'bg-amber-950 text-amber-400 border border-amber-800';
  if (cleanTier.startsWith('7')) return 'bg-purple-950 text-purple-300 border border-purple-800';
  if (cleanTier.startsWith('8')) return 'bg-amber-400/20 text-yellow-300 border border-yellow-600';
  return 'bg-gray-800 text-gray-300';
};

export const getMaterialApiId = (matType, tier) => {
  const parts = String(tier).split('.');
  const baseTier = parts[0];
  const enchant = parts[1] || '0';
  const suffix = (enchant !== '0' && enchant !== '') ? `_LEVEL${enchant}@${enchant}` : '';
  return `T${baseTier}_${matType}${suffix}`;
};

export const matchItemCategory = (item, target) => {
  if (!target || target === 'none') return false;
  if (target === 'all') return true;

  if (target === '金屬頭盔' || target === '板甲頭盔') return (item.subcat === '板甲頭盔' || item.subcat === '板甲防具') && item.name.includes('頭盔');
  if (target === '金屬護甲' || target === '板甲護甲') return (item.subcat === '板甲護甲' || item.subcat === '板甲防具') && item.name.includes('護甲');
  if (target === '金屬長靴' || target === '板甲長靴') return (item.subcat === '板甲長靴' || item.subcat === '板甲防具') && item.name.includes('長靴');

  if (target === '皮甲兜帽') return (item.subcat === '皮甲兜帽' || item.subcat === '皮甲防具') && item.name.includes('兜帽');
  if (target === '皮外套') return (item.subcat === '皮外套' || item.subcat === '皮甲防具') && item.name.includes('外套');
  if (target === '皮鞋') return (item.subcat === '皮鞋' || item.subcat === '皮甲防具') && item.name.includes('鞋');

  if (target === '布甲風帽') return (item.subcat === '布甲風帽' || item.subcat === '布甲防具') && item.name.includes('風帽');
  if (target === '布長袍') return (item.subcat === '布長袍' || item.subcat === '布甲防具') && item.name.includes('長袍');
  if (target === '布便鞋') return (item.subcat === '布便鞋' || item.subcat === '布甲防具') && item.name.includes('便鞋');

  if (target === '盾牌') return item.name.includes('盾牌');
  if (target === '火炬') return item.name.includes('火炬');
  if (target === '咒法之書') return item.name.includes('咒法之書') || item.name.includes('寶典');
  if (target === '背包') return item.name.includes('背包') || item.subcat === '背包';
  if (target === '披風') return item.name.includes('披風') || item.subcat === '披風';

  if (item.subcat === target) return true;
  if (item.name.includes(target)) return true;

  return false;
};

export const getRoyalItemCost = (item, isFocus, forceRune = null) => {
  if (!item) return 0;
  const useRune = (forceRune !== null && forceRune !== undefined)
    ? !!(forceRune && item.rune_enchant && item.rune_enchant.applicable)
    : !!(item.rune_enchant && item.rune_enchant.royal_is_cheaper);
  if (useRune) {
    const c = isFocus ? item.rune_enchant.royal_enchant_cost_focus : item.rune_enchant.royal_enchant_cost_no_focus;
    if (c > 0) return c;
  }
  const raw = item.royal_raw_cost || item.raw_cost || 0;
  if (raw <= 0) return 0;
  const rrr = isFocus
    ? (item.royal_rrr_focus || 0.479)
    : (item.royal_rrr_no_focus || 0.248);
  return Math.round(raw * (1.0 - rrr));
};

// 模擬在工坊返還機制下，持有 initialMats 份材料循環製作，最多可製作幾件裝備
export const simulateCraftCount = (initialMats, perPiece, rrr) => {
  if (perPiece <= 0) return 0;
  let mats = Math.floor(initialMats);
  let crafted = 0;
  let guard = 0;
  while (mats >= perPiece && guard < 100000) {
    const batch = Math.floor(mats / perPiece);
    const used = batch * perPiece;
    crafted += batch;
    mats = mats - used + Math.floor(used * rrr);
    guard++;
  }
  return crafted;
};

// 二分搜尋：找出返還後繼續製作能做滿 targetQty 件的「最小精準採購量」
export const calcExactRecycledBuyQty = (perPiece, targetQty, rrr) => {
  if (perPiece <= 0 || targetQty <= 0) return 0;
  const gross = perPiece * targetQty;
  if (rrr <= 0) return gross;
  let lo = Math.max(perPiece, Math.floor(gross * (1.0 - rrr)));
  let hi = gross;
  let ans = gross;
  while (lo <= hi) {
    const mid = Math.floor((lo + hi) / 2);
    if (simulateCraftCount(mid, perPiece, rrr) >= targetQty) {
      ans = mid;
      hi = mid - 1;
    } else {
      lo = mid + 1;
    }
  }
  return ans;
};

// 單品項採精準模擬，多品項共用材料池採淨耗加最小尾數緩衝
export const computeExactPoolBuyQty = (entry) => {
  if (entry.is_rune) return entry.gross_qty;
  if (entry.item_count === 1) {
    return calcExactRecycledBuyQty(entry.single_per_piece, entry.single_qty, entry.single_rrr);
  }
  const gross = entry.gross_qty || 0;
  if (gross <= 0) return 0;
  const rawNet = entry.raw_net_float || 0;
  const weightedRrr = 1.0 - (rawNet / gross);
  const tailBuffer = Math.ceil((entry.min_per_piece || 1) * Math.max(0, weightedRrr));
  return Math.min(gross, Math.max(entry.max_per_piece || 1, Math.ceil(rawNet + tailBuffer)));
};
