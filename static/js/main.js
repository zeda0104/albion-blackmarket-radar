// 前端主入口：組裝各業務領域 Composable 並掛載 Vue 3 應用
import {
  workshopOptions,
  tierOptions,
  allTiers,
  royalCityOptions,
  MARKET_CITIES,
  GLOSSARY_ITEMS,
  formatMaterialAge,
  formatNumber,
  formatSignedNumber,
  getProfitTextClass,
  getProfitSubTextClass,
  formatSilverShort,
  formatDailyVol,
  formatTime,
  formatTaipeiDateTime,
  getMaterialSpreadStatus,
  getPriceAgeBadgeClass,
  getBubbleBadgeClass,
  getLiquidityBadgeClass,
  getCityBadgeClass,
  getTierBadgeClass,
  getArtifactTierBadgeClass,
  getArtifactTierShortLabel,
} from './utils.js?v=20261220b';
import { createCoreState } from './state.js?v=20261220b';
import { useLedger } from './ledger.js?v=20261220b';
import { useSpecs } from './specs.js?v=20261220b';
import { useRadar } from './radar.js?v=20261220b';
import { useRoyal } from './royal.js?v=20261220b';
import { useBatch } from './batch.js?v=20261220b';
import { useMammoth } from './mammoth.js?v=20261220b';
import { useRefining } from './refining.js?v=20261221a';

const { createApp, onMounted, onUnmounted } = window.Vue;

const appInstance = createApp({
  setup() {
    const state = createCoreState();
    const specHooks = { recomputeEquipment: null };
    const ledger = useLedger(state);
    const specs = useSpecs(state, ledger, specHooks);
    const radar = useRadar(state, specs);
    specHooks.recomputeEquipment = (eq) => {
      radar.recomputeItemRuneEnchant(eq);
      radar.recomputeItemRoyalDepth(eq);
    };
    const royal = useRoyal(state, radar, specs);
    const batch = useBatch(state, specs, radar, ledger, royal);
    const mammoth = useMammoth(state);
    const refining = useRefining(state, specs, ledger);

    const handleGlobalKeydown = (e) => {
      if (e.key === 'Escape') {
        if (state.showGlossaryModal.value) state.showGlossaryModal.value = false;
        else if (state.showBackupModal.value) state.showBackupModal.value = false;
        else if (state.showSettingsModal.value) state.showSettingsModal.value = false;
        else if (state.showDepthModal.value) state.showDepthModal.value = false;
      }
    };

    onMounted(async () => {
      window.addEventListener('keydown', handleGlobalKeydown);
      await specs.loadSpecsData();
      await radar.loadRadarData();
      if (!state.refiningItems.value.length) {
        await refining.loadRefiningData();
      }
      await ledger.loadLedgerData();
      state.settingsForm.value.server = state.serverKey.value;
      if (state.batchList.value.length > 0 && state.batchSourceMode.value === 'buy') {
        batch.fetchBatchMarketDepth();
      }
    });

    onUnmounted(() => {
      window.removeEventListener('keydown', handleGlobalKeydown);
    });

    return {
      // 靜態選項與純格式化函式
      workshopOptions,
      tierOptions,
      allTiers,
      royalCityOptions,
      MARKET_CITIES,
      GLOSSARY_ITEMS,
      formatMaterialAge,
      formatNumber,
      formatSignedNumber,
      getProfitTextClass,
      getProfitSubTextClass,
      formatSilverShort,
      formatDailyVol,
      formatTime,
      formatTaipeiDateTime,
      getMaterialSpreadStatus,
      getPriceAgeBadgeClass,
      getBubbleBadgeClass,
      getLiquidityBadgeClass,
      getCityBadgeClass,
      getTierBadgeClass,
      getArtifactTierBadgeClass,
      getArtifactTierShortLabel,
      // 共享狀態 refs 與通用互動
      ...state,
      // 業務領域 Composable 匯出
      ...ledger,
      ...specs,
      ...radar,
      ...royal,
      ...batch,
      ...mammoth,
      ...refining,
    };
  },
});

try {
  appInstance.mount('#app');
  window.__ALBION_MOUNTED__ = true;
  const bootEl = document.getElementById('boot-loader');
  if (bootEl) bootEl.remove();
} catch (err) {
  console.error('[啟動錯誤] Vue 掛載失敗:', err);
  if (typeof window.__ALBION_BOOT_FAIL__ === 'function') {
    window.__ALBION_BOOT_FAIL__(err && err.message ? err.message : String(err));
  }
}
