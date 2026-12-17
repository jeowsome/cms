<template>
  <div class="mt-skeleton rounded-xl bg-stone-200/70" aria-hidden="true" />
</template>

<style scoped>
.mt-skeleton { position: relative; overflow: hidden; }
.mt-skeleton::after {
  content: "";
  position: absolute;
  inset: 0;
  transform: translateX(-100%);
  background: linear-gradient(90deg, transparent, rgba(255, 255, 255, 0.65), transparent);
  animation: mt-shimmer 1.35s infinite ease-in-out;
}
@keyframes mt-shimmer { to { transform: translateX(100%); } }
@media (prefers-reduced-motion: reduce) {
  .mt-skeleton::after { animation: none; }
}
</style>
