<script setup lang="ts">
import PoolListView from "./components/PoolListView.vue";
import PoolDetailView from "./components/PoolDetailView.vue";

// "/" lists the pools, "/<id>" shows the detail of one pool.
function poolIdFromPath(path: string): number | null {
  const match = path.match(/^\/(\d+)\/?$/);
  return match ? Number(match[1]) : null;
}

const currentId = poolIdFromPath(window.location.pathname);
</script>

<template>
  <div v-if="currentId === null">
    <nav class="navbar navbar-expand-lg starez-bar">
      <div class="container-fluid mx-4">
        <img class="logo" src="./assets/starez.svg" alt="Starez" />
        <a class="navbar-brand" href="/">Obsazenost sportovišť</a>
      </div>
    </nav>
    <div class="container pt-4">
      <PoolListView />
    </div>
  </div>
  <div v-else class="h-100">
    <PoolDetailView :pool-id="currentId" />
  </div>
</template>

<style scoped>
.logo {
  max-height: 28px;
}

.starez-bar {
  height: 100px;
}
</style>
