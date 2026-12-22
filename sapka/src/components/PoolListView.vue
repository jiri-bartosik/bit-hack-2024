<script setup lang="ts">
import { pools } from "../helpers/pools";
</script>

<template>
  <h1 class="visually-hidden">Obsazenost sportovišť</h1>
  <div class="row gy-5">
    <div v-for="pool in pools" :key="pool.id" class="col d-flex justify-content-center">
      <div class="card" style="width: 18rem">
        <img class="card-img-top custom-img" :src="pool.imageUrl" :alt="pool.name" />
        <div class="card-body">
          <h5 class="card-title">{{ pool.name }}</h5>
          <p class="card-text">{{ pool.description }}</p>
          <a :href="`/${pool.id}`" class="btn btn-primary">Detail</a>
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
