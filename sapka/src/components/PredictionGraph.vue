<script setup lang="ts">
import { Chart, registerables, type ScriptableLineSegmentContext } from "chart.js";
import { nextTick, onBeforeUnmount, onMounted, ref, useTemplateRef } from "vue";
import { API_URL, TIMEZONE } from "../config";

Chart.register(...registerables);

interface Prediction {
  id: number;
  name: string;
  date: string;
  open: boolean;
  opening_hours: number[];
  data: number[];
  temperature: number | null;
  temperature_source: "request" | "forecast" | "monthly average" | null;
}

const props = defineProps<{ poolId: number }>();

const canvas = useTemplateRef<HTMLCanvasElement>("canvas");
const state = ref<"loading" | "ready" | "closed" | "error">("loading");
const prediction = ref<Prediction | null>(null);
let chart: Chart<"line"> | null = null;

const PAST = { line: "rgba(192, 75, 75, 1)", fill: "rgba(192, 75, 75, 0.5)" };
const UPCOMING = { line: "rgba(75, 192, 192, 1)", fill: "rgba(75, 192, 192, 0.1)" };

const TEMPERATURE_SOURCES: Record<NonNullable<Prediction["temperature_source"]>, string> = {
  forecast: "předpověď",
  "monthly average": "průměr pro tento měsíc",
  request: "zadaná teplota",
};

function currentHourInBrno(): number {
  const hour = new Intl.DateTimeFormat("en-GB", {
    hour: "numeric",
    hourCycle: "h23",
    timeZone: TIMEZONE,
  }).format(new Date());
  return Number(hour);
}

async function fetchPrediction(poolId: number): Promise<Prediction> {
  const response = await fetch(`${API_URL}/predictions/${poolId}`);
  if (!response.ok) {
    throw new Error(`HTTP ${response.status}`);
  }
  return response.json();
}

function drawChart(element: HTMLCanvasElement, data: Prediction) {
  // Hours that have already started are drawn solid, the rest of the day dashed.
  const hour = currentHourInBrno();
  const firstUpcoming = data.opening_hours.findIndex((h) => h > hour);
  const nowIndex = firstUpcoming === -1 ? data.opening_hours.length : firstUpcoming - 1;
  const isUpcoming = (ctx: ScriptableLineSegmentContext) => ctx.p0DataIndex >= nowIndex;

  chart = new Chart(element, {
    type: "line",
    data: {
      labels: data.opening_hours.map((h) => `${h}:00`),
      datasets: [
        {
          label: "Návštěvníci",
          data: data.data,
          fill: true,
          tension: 0.35,
          pointBorderColor: "rgba(30, 30, 30, 0.5)",
          pointBackgroundColor: "rgba(30, 30, 30, 0.5)",
          segment: {
            borderColor: (ctx) => (isUpcoming(ctx) ? UPCOMING.line : PAST.line),
            borderDash: (ctx) => (isUpcoming(ctx) ? [8, 10] : undefined),
            backgroundColor: (ctx) => (isUpcoming(ctx) ? UPCOMING.fill : PAST.fill),
          },
        },
      ],
    },
    options: {
      plugins: { legend: { display: false } },
      scales: {
        y: { beginAtZero: true, title: { display: true, text: "Příchody za hodinu" } },
      },
    },
  });
}

onMounted(async () => {
  try {
    const data = await fetchPrediction(props.poolId);
    prediction.value = data;
    state.value = data.open ? "ready" : "closed";
    if (data.open) {
      await nextTick();
      if (canvas.value) drawChart(canvas.value, data);
    }
  } catch (error) {
    console.error("Error fetching prediction:", error);
    state.value = "error";
  }
});

onBeforeUnmount(() => chart?.destroy());
</script>

<template>
  <div class="graph">
    <div v-if="state === 'loading'" class="spinner-grow" role="status">
      <span class="visually-hidden">Načítání…</span>
    </div>
    <p v-else-if="state === 'closed'" class="mb-0">Koupaliště je dnes mimo sezónu zavřené.</p>
    <p v-else-if="state === 'error'" class="text-danger mb-0">
      Predikci se nepodařilo načíst. Běží backend na {{ API_URL }}?
    </p>
    <template v-else-if="prediction">
      <canvas ref="canvas" role="img" aria-label="Graf předpokládaného počtu návštěvníků v jednotlivých hodinách dne"></canvas>
      <p class="text-body-secondary small mt-2 mb-0">
        Plná čára: uplynulé hodiny, čárkovaná: zbytek dne.
        Odhad pro denní maximum {{ prediction.temperature }} °C
        ({{ prediction.temperature_source ? TEMPERATURE_SOURCES[prediction.temperature_source] : "zdroj neznámý" }}).
      </p>
    </template>
  </div>
</template>

<style scoped>
.graph {
  width: 100%;
  height: 100%;
}
</style>
