// 記帳本業務邏輯
import { apiGetLedger, apiAddLedger, apiDeleteLedger, apiRestoreLedger } from './api.js?v=20261220a';
import { safeParseLocalStorage } from './utils.js?v=20261220a';

export function useLedger(state) {
  const { computed, watch } = window.Vue;
  const {
    newRecord,
    instantTaxPct,
    orderFeePct,
    sellMode,
    ledgerRecords,
    ledgerSummary,
    ledgerFormError,
    currentTab,
  } = state;

  const calculateAutoFee = () => {
    if (newRecord.value.type === '支出') {
      newRecord.value.fee = 0;
      return;
    }
    const qty = Number(newRecord.value.qty) || 0;
    const price = Number(newRecord.value.price) || 0;
    const gross = qty * price;
    if (gross <= 0) {
      newRecord.value.fee = 0;
      return;
    }
    if (newRecord.value.sell_mode === 'order') {
      const rate = (instantTaxPct.value || 4.0) + (orderFeePct.value || 2.5);
      newRecord.value.fee = Math.round(gross * (rate / 100.0));
    } else if (newRecord.value.sell_mode === 'instant') {
      const rate = instantTaxPct.value || 4.0;
      newRecord.value.fee = Math.round(gross * (rate / 100.0));
    }
  };

  const currentTaxRateText = computed(() => {
    if (newRecord.value.type !== '收入') return '';
    if (newRecord.value.sell_mode === 'order') {
      const rate = ((instantTaxPct.value || 4.0) + (orderFeePct.value || 2.5)).toFixed(1);
      return `掛單 ${rate}%`;
    } else if (newRecord.value.sell_mode === 'instant') {
      const rate = (instantTaxPct.value || 4.0).toFixed(1);
      return `直接 ${rate}%`;
    }
    return '免稅 0%';
  });

  const getRecordMode = (r) => {
    if (r.mode && r.mode !== '-') {
      if (r.mode === 'order') return '掛單賣出';
      if (r.mode === 'instant') return '直接賣出';
      return r.mode;
    }
    if (r.type !== '收入') return '-';
    if (!r.fee || r.fee === 0) return '免稅';
    const gross = (r.qty || 1) * (r.price || 0);
    if (gross > 0) {
      const feePct = (r.fee / gross) * 100;
      return feePct >= 5.0 ? '掛單賣出' : '直接賣出';
    }
    return '直接賣出';
  };

  watch(
    [() => newRecord.value.type, () => newRecord.value.sell_mode, () => newRecord.value.qty, () => newRecord.value.price, instantTaxPct, orderFeePct],
    ([newType], [oldType]) => {
      if (newType === '收入' && oldType === '支出') {
        if (!newRecord.value.sell_mode || newRecord.value.sell_mode === 'none') {
          newRecord.value.sell_mode = sellMode.value === 'order' ? 'order' : 'instant';
        }
      }
      calculateAutoFee();
    }
  );

  const calcPreviewTotal = computed(() => {
    const q = Number(newRecord.value.qty) || 0;
    const p = Number(newRecord.value.price) || 0;
    const f = Number(newRecord.value.fee) || 0;
    return newRecord.value.type === '支出' ? (q * p) + f : Math.max(0, (q * p) - f);
  });

  const loadLedgerData = async () => {
    try {
      const res = await apiGetLedger();
      const data = await res.json();
      const serverRecords = data.records || [];
      const localSaved = safeParseLocalStorage('albion_ledger_records', []);

      // 伺服器重啟保護：如果伺服器因 Render 容器休眠重啟而清空，但本地快取有記錄，自動恢復並還原伺服器
      if (serverRecords.length === 0 && localSaved.length > 0) {
        console.log('[系統] 檢測到伺服器記帳紀錄為空，自本地快取恢復 ' + localSaved.length + ' 筆紀錄並還原後端');
        ledgerRecords.value = localSaved;
        let inc = 0;
        let exp = 0;
        localSaved.forEach(r => {
          if (r.type === '收入') inc += (r.total || 0);
          else exp += (r.total || 0);
        });
        ledgerSummary.value = {
          total_income: inc,
          total_expense: exp,
          net_profit: inc - exp,
        };
        apiRestoreLedger(localSaved).catch(err => console.warn('自動還原記帳本失敗:', err));
      } else {
        ledgerRecords.value = serverRecords;
        localStorage.setItem('albion_ledger_records', JSON.stringify(serverRecords));
        ledgerSummary.value = {
          total_income: data.total_income || 0,
          total_expense: data.total_expense || 0,
          net_profit: data.net_profit || 0,
        };
      }
    } catch (e) {
      console.error(e);
      const localSaved = safeParseLocalStorage('albion_ledger_records', []);
      if (localSaved.length > 0) {
        ledgerRecords.value = localSaved;
        let inc = 0;
        let exp = 0;
        localSaved.forEach(r => {
          if (r.type === '收入') inc += (r.total || 0);
          else exp += (r.total || 0);
        });
        ledgerSummary.value = { total_income: inc, total_expense: exp, net_profit: inc - exp };
      }
    }
  };

  const submitLedger = async () => {
    ledgerFormError.value = '';
    const trimmedName = String(newRecord.value.name || '').trim();
    const qtyVal = Number(newRecord.value.qty);
    const priceVal = Number(newRecord.value.price);
    if (!trimmedName) {
      ledgerFormError.value = '請輸入物品／材料名稱後再儲存！';
      return;
    }
    if (!qtyVal || qtyVal < 1) {
      ledgerFormError.value = '數量必須大於等於 1。';
      return;
    }
    if (!priceVal || priceVal <= 0) {
      ledgerFormError.value = '單價必須大於 0 銀幣。';
      return;
    }
    try {
      const payload = {
        ...newRecord.value,
        name: trimmedName,
        mode: newRecord.value.type === '收入'
          ? (newRecord.value.sell_mode === 'order' ? '掛單賣出' : (newRecord.value.sell_mode === 'instant' ? '直接賣出' : '免稅'))
          : '-',
      };
      const res = await apiAddLedger(payload);
      const data = await res.json();
      if (data.success) {
        await loadLedgerData();
        newRecord.value.name = '';
        newRecord.value.price = 0;
        newRecord.value.fee = 0;
      }
    } catch (e) {
      ledgerFormError.value = '新增失敗: ' + e.message;
    }
  };

  const deleteRecord = async (id) => {
    if (!confirm('確認刪除此紀錄？')) return;
    try {
      const res = await apiDeleteLedger(id);
      const data = await res.json();
      if (data.success) await loadLedgerData();
    } catch (e) {
      alert(e.message);
    }
  };

  const openFastLedger = (item, quality) => {
    currentTab.value = 'ledger';
    newRecord.value.type = '收入';
    newRecord.value.sell_mode = sellMode.value === 'order' ? 'order' : 'instant';
    newRecord.value.tier = `T${item.tier}`;
    newRecord.value.name = item.name.replace('T' + item.tier + ' ', '');
    newRecord.value.quality = quality.quality_name.split(' ')[0];
    newRecord.value.qty = 1;
    const p = quality.eff_price || quality.bm_price || 0;
    newRecord.value.price = p;
    calculateAutoFee();
  };

  return {
    calculateAutoFee,
    currentTaxRateText,
    getRecordMode,
    calcPreviewTotal,
    loadLedgerData,
    submitLedger,
    deleteRecord,
    openFastLedger,
  };
}
