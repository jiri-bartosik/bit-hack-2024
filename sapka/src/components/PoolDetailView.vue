<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import WeatherSunnyIcon from "vue-material-design-icons/WeatherSunny.vue";
import WeatherCloudIcon from "vue-material-design-icons/WeatherCloudy.vue";
import WeatherPartialIcon from "vue-material-design-icons/WeatherPartlyCloudy.vue";
import TemperatureIcon from "vue-material-design-icons/Thermometer.vue";
import RainIcon from "vue-material-design-icons/Water.vue";
import PredictionGraph from "./PredictionGraph.vue";
import { getPoolById } from "../helpers/pools";
import { BRNO, TIMEZONE } from "../config";

const props = defineProps<{ poolId: number }>();

const pool = computed(() => getPoolById(props.poolId));

interface Weather {
  temperature: number;
  rain: number;
  cloudCover: number;
}

const weather = ref<Weather | null>(null);
const weatherState = ref<"loading" | "ready" | "error">("loading");

async function fetchWeather(): Promise<Weather> {
  const params = new URLSearchParams({
    latitude: String(BRNO.latitude),
    longitude: String(BRNO.longitude),
    current: "temperature_2m,rain,cloud_cover",
    timezone: TIMEZONE,
  });
  const response = await fetch(`https://api.open-meteo.com/v1/forecast?${params}`);
  if (!response.ok) {
    throw new Error(`HTTP ${response.status}`);
  }
  const { current } = await response.json();
  return {
    temperature: current.temperature_2m,
    rain: current.rain,
    cloudCover: current.cloud_cover,
  };
}

onMounted(async () => {
  try {
    weather.value = await fetchWeather();
    weatherState.value = "ready";
  } catch (error) {
    console.error("Error fetching weather data:", error);
    weatherState.value = "error";
  }
});
</script>

<template>
  <div v-if="pool" class="h-100">
    <nav class="navbar bg-body-secondary px-4">
      <div class="container-fluid">
        <h1 class="navbar-brand mb-0 h1">{{ pool.name }}</h1>
        <a href="/" class="btn btn-outline-primary">Ostatní sportoviště</a>
      </div>
    </nav>
    <div class="card mx-4 my-4">
      <div class="card-header d-flex">Informace o sportovišti</div>
      <div class="card-body">
        <div class="row d-flex align-items-stretch">
          <div class="col-12 col-md-4 py-2" style="min-width: 300px">
            <div class="card">
              <img class="custom-img" :src="pool.imageUrl" :alt="pool.name" />
              <div class="card-body">
                <ul class="list-group list-group-flush">
                  <li class="list-group-item">{{ pool.description }}</li>
                  <li class="list-group-item">{{ pool.covered ? "Krytý bazén" : "Venkovní bazén" }}</li>
                </ul>
              </div>
            </div>
          </div>
          <div class="col-12 col-md-8 py-2" style="min-width: 300px">
            <div class="card h-100">
              <div class="card-header">Počasí v Brně</div>
              <div class="card-body d-flex align-items-center justify-content-center">
                <div v-if="weather" class="row d-flex flex-grow-1">
                  <div class="col-12 col-md px-4 d-flex flex-column justify-content-center align-items-center py-2">
                    <weather-sunny-icon v-if="weather.cloudCover < 25" :size="60" fill-color="#ffd500" />
                    <weather-cloud-icon v-else-if="weather.cloudCover > 70" :size="60" fill-color="#b0b0b0" />
                    <weather-partial-icon v-else :size="60" fill-color="#9df2f9" />
                    <div class="fs-3">{{ weather.cloudCover }} %</div>
                  </div>
                  <div class="col-12 col-md px-4 d-flex flex-column justify-content-center align-items-center py-2">
                    <temperature-icon :size="60" fill-color="#2a2927" />
                    <div class="fs-3">{{ weather.temperature }} &deg;C</div>
                    <div class="small text-body-secondary">aktuálně</div>
                  </div>
                  <div class="col-12 col-md px-4 d-flex flex-column justify-content-center align-items-center py-2">
                    <rain-icon :size="60" fill-color="#00aaff" />
                    <div class="fs-3">{{ weather.rain }} mm</div>
                  </div>
                </div>
                <div v-else-if="weatherState === 'loading'" class="spinner-grow" role="status">
                  <span class="visually-hidden">Načítání…</span>
                </div>
                <p v-else class="text-body-secondary mb-0">Počasí se nepodařilo načíst.</p>
              </div>
              <div class="card-footer small text-body-secondary">
                Data:
                <a href="https://open-meteo.com/" target="_blank" rel="noopener">Open-Meteo.com</a>
                (<a href="https://creativecommons.org/licenses/by/4.0/" target="_blank" rel="noopener">CC BY 4.0</a>)
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <div class="card mx-4 my-4">
      <div class="card-header">Predikce využití pro dnešní den</div>
      <div class="card-body">
        <PredictionGraph :pool-id="pool.id" />
      </div>
    </div>
  </div>
  <div v-else>
    <div class="d-flex flex-column min-vh-100 justify-content-center align-items-center">
      <div class="card border-danger" style="width: 18rem">
        <div class="card-body">
          <h5 class="card-title">Ale ne!</h5>
          <h6 class="card-subtitle mb-2 text-body-secondary">Bazén nenalezen</h6>
          <p class="card-text">Zkontrolujte adresu nebo se vraťte na hlavní stranu.</p>
          <a href="/" class="card-link">Seznam bazénů</a>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.custom-img {
  height: 100px;
  object-fit: cover;
  width: 100%;
}
</style>
