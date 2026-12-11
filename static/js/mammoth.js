// 猛獁之路任務樹與進度試算

export function useMammoth(state) {
  const { computed } = window.Vue;
  const {
    userBaseCapital,
    ledgerSummary,
    mammothTarget,
    dailyQuests,
    activeStageFilter,
    currentTab,
    sellMode,
    profitFilter,
    sortBy,
    selectedWorkshop,
    journalSubsidyMode,
    copyTextWithFeedback,
  } = state;

  const currentTotalCapital = computed(() => {
    return (userBaseCapital.value || 0) + (ledgerSummary.value.net_profit || 0);
  });

  const mammothProgressPct = computed(() => {
    const target = mammothTarget.value || 360000000;
    const current = currentTotalCapital.value;
    return Math.min(100, Math.max(0, (current / target) * 100)).toFixed(1);
  });

  const currentStage = computed(() => {
    const cap = currentTotalCapital.value;
    if (cap < 50000000) return 1;
    if (cap < 120000000) return 2;
    if (cap < 240000000) return 3;
    return 4;
  });

  const toggleDailyQuest = (index) => {
    if (!dailyQuests.value[index]) return;
    dailyQuests.value[index].done = !dailyQuests.value[index].done;
    if (dailyQuests.value[index].done) {
      copyTextWithFeedback(`🎉 任務完成：${dailyQuests.value[index].title}`, '進度推進');
    }
  };

  const resetDailyQuests = () => {
    dailyQuests.value.forEach(q => { q.done = false; });
    copyTextWithFeedback('今日任務清單已重置！開始新的一天。', '重置成功');
  };

  const activeStageName = computed(() => {
    if (activeStageFilter.value === 1) return '階段 I：20M 起步極速拓荒';
    if (activeStageFilter.value === 2) return '階段 II：50M 工人生態產能擴張';
    if (activeStageFilter.value === 3) return '階段 III：120M 批量掛單深度套利';
    if (activeStageFilter.value === 4) return '階段 IV：240M 終極暴利全明星衝刺 (猛獁 360M 提車 💀)';
    return '';
  });

  const activeStageDesc = computed(() => {
    if (activeStageFilter.value === 1) return '僅顯示 T4~T5 低單價、高日均流動 (≥15)、無暴漲虛單之穩健品項，100% 砸單現折。';
    if (activeStageFilter.value === 2) return '聚焦獵人小屋產線 (弓/矛/皮甲) 與 T5~T6，填滿 15 位 T6 獵人工人 22hr 循環。';
    if (activeStageFilter.value === 3) return '覆蓋 T6.0~T6.2，啟用掛單模式 (Order 6.5%)，依向下相容保底有效價出貨。';
    if (activeStageFilter.value === 4) return '以每日暴利潛力榜首為準，單品日賺數百萬，一鼓作氣買下猛獁象！';
    return '';
  });

  const applyStageFilter = (stageNum) => {
    activeStageFilter.value = stageNum;
    currentTab.value = 'radar';
    if (stageNum === 1) {
      sellMode.value = 'instant';
      profitFilter.value = 'profitable';
      sortBy.value = 'potential_desc';
      copyTextWithFeedback('🎯 已套用【階段 I：20M 起跑低風險拓荒】篩選！', '任務模式');
    } else if (stageNum === 2) {
      selectedWorkshop.value = '獵人';
      journalSubsidyMode.value = 'laborer';
      sortBy.value = 'potential_desc';
      copyTextWithFeedback('🏹 已套用【階段 II：工人生態圈產線】篩選！', '任務模式');
    } else if (stageNum === 3) {
      sellMode.value = 'order';
      selectedWorkshop.value = 'all';
      sortBy.value = 'potential_desc';
      copyTextWithFeedback('💰 已套用【階段 III：批量掛單高收益】篩選！', '任務模式');
    } else if (stageNum === 4) {
      selectedWorkshop.value = 'all';
      sortBy.value = 'potential_desc';
      copyTextWithFeedback('🚀 已套用【階段 IV：終局猛獁衝刺】篩選！', '任務模式');
    }
  };

  const clearStageFilter = () => {
    activeStageFilter.value = 0;
    copyTextWithFeedback('已清除任務階段篩選，恢復完整雷達檢視。', '清除成功');
  };

  return {
    currentTotalCapital,
    mammothProgressPct,
    currentStage,
    toggleDailyQuest,
    resetDailyQuests,
    activeStageName,
    activeStageDesc,
    applyStageFilter,
    clearStageFilter,
  };
}
