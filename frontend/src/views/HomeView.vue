<script setup>
import { ref } from "vue";
import { useRouter } from "vue-router";
import SearchBox from "../components/SearchBox.vue";
import SiteFooter from "../components/SiteFooter.vue";
import SiteHeader from "../components/SiteHeader.vue";

const router = useRouter();
const query = ref("");

const examples = [
  { icon: "eco", label: "Energías renovables en México", tint: "green" },
  { icon: "account_balance", label: "Historia de México", tint: "violet" },
  { icon: "science", label: "Inteligencia artificial", tint: "blue" },
];

function search(value) {
  router.push({ name: "results", query: { q: value } });
}
</script>

<template>
  <div class="page-shell home-view">
    <SiteHeader active="search" />
    <main class="home-main">
      <section class="hero">
        <div class="hero__badge">
          <span class="hero__badge-dot"></span>
          Búsqueda inteligente en español
        </div>
        <h1>Encuentra lo que<br /><span>realmente importa.</span></h1>
        <p class="hero__description">
          Explora información relevante con un buscador creado para entender
          mejor el español.
        </p>
        <div class="hero__search">
          <SearchBox v-model="query" hero @search="search" />
        </div>
        <p class="hero__hint">
          Prueba con una frase, varias palabras o una consulta booleana.
        </p>
        <div class="popular-searches">
          <span>Búsquedas populares</span>
          <button
            v-for="example in examples"
            :key="example.label"
            class="popular-searches__item"
            type="button"
            @click="search(example.label)"
          >
            <span class="material-symbols-outlined" :class="`popular-searches__icon--${example.tint}`" aria-hidden="true">{{ example.icon }}</span>
            {{ example.label }}
          </button>
        </div>
      </section>

      <section class="features" aria-label="Características">
        <article class="feature-card">
          <span class="feature-card__icon feature-card__icon--purple material-symbols-outlined" aria-hidden="true">target</span>
          <div>
            <h2>Resultados relevantes</h2>
            <p>Encuentra documentos ordenados por su relación con tu consulta.</p>
          </div>
        </article>
        <article class="feature-card">
          <span class="feature-card__icon feature-card__icon--blue material-symbols-outlined" aria-hidden="true">tune</span>
          <div>
            <h2>Refina tu búsqueda</h2>
            <p>Usa filtros y opciones avanzadas para explorar con precisión.</p>
          </div>
        </article>
        <article class="feature-card">
          <span class="feature-card__icon feature-card__icon--green material-symbols-outlined" aria-hidden="true">translate</span>
          <div>
            <h2>Pensado en español</h2>
            <p>Consulta sugerencias y correcciones mientras escribes.</p>
          </div>
        </article>
      </section>

      <RouterLink class="home-advanced-link" to="/advanced">
        ¿Necesitas más control? Prueba la búsqueda avanzada
        <span class="material-symbols-outlined" aria-hidden="true">arrow_forward</span>
      </RouterLink>
    </main>
    <SiteFooter />
  </div>
</template>

<style scoped>
.home-view {
  background:
    radial-gradient(ellipse at 50% 12%, rgba(233, 221, 251, 0.53), transparent 40%),
    var(--surface);
}

.home-main {
  width: min(100% - 48px, 1120px);
  flex: 1;
  margin-inline: auto;
  padding: clamp(52px, 8vh, 96px) 0 42px;
}

.hero {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
}

.hero__badge {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  border: 1px solid var(--outline-soft);
  border-radius: 999px;
  padding: 7px 13px;
  color: var(--primary-dark);
  background: rgba(255, 255, 255, 0.72);
  font-size: 12px;
  font-weight: 600;
}

.hero__badge-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #54a879;
  box-shadow: 0 0 0 3px rgba(84, 168, 121, 0.14);
}

.hero h1 {
  margin: 24px 0 12px;
  color: var(--ink);
  font-size: clamp(40px, 6vw, 66px);
  font-weight: 600;
  letter-spacing: -0.055em;
  line-height: 1.06;
}

.hero h1 span {
  color: var(--primary);
}

.hero__description {
  max-width: 570px;
  margin: 0;
  color: var(--muted);
  font-size: 16px;
  line-height: 1.65;
}

.hero__search {
  width: min(100%, 760px);
  margin-top: 32px;
  text-align: left;
}

.hero__hint {
  margin: 11px 0 0;
  color: var(--muted-light);
  font-size: 12px;
}

.popular-searches {
  display: flex;
  align-items: center;
  justify-content: center;
  flex-wrap: wrap;
  gap: 9px;
  margin-top: 24px;
  color: var(--muted-light);
  font-size: 12px;
}

.popular-searches > span {
  margin-right: 2px;
  font-weight: 600;
}

.popular-searches__item {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  border: 1px solid var(--outline-soft);
  border-radius: 999px;
  padding: 7px 10px;
  color: var(--muted);
  background: rgba(255, 255, 255, 0.8);
  font-size: 11px;
  transition:
    border-color 120ms ease-out,
    color 120ms ease-out,
    background 120ms ease-out;
}

.popular-searches__item:hover {
  border-color: var(--lavender);
  color: var(--primary-dark);
  background: var(--lilac);
}

.popular-searches__item .material-symbols-outlined {
  font-size: 16px;
}

.popular-searches__icon--green {
  color: #438d62;
}

.popular-searches__icon--violet {
  color: var(--primary);
}

.popular-searches__icon--blue {
  color: #437bac;
}

.features {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 16px;
  margin-top: clamp(44px, 7vh, 78px);
}

.feature-card {
  display: flex;
  min-height: 116px;
  align-items: flex-start;
  gap: 14px;
  border: 1px solid var(--outline-soft);
  border-radius: 14px;
  padding: 20px;
  background: rgba(255, 255, 255, 0.78);
  box-shadow: var(--shadow);
}

.feature-card__icon {
  display: grid;
  width: 38px;
  height: 38px;
  flex: 0 0 auto;
  place-items: center;
  border-radius: 11px;
  font-size: 21px;
}

.feature-card__icon--purple {
  color: var(--primary);
  background: var(--lilac);
}

.feature-card__icon--blue {
  color: #437bac;
  background: #eaf3fa;
}

.feature-card__icon--green {
  color: #438d62;
  background: #eaf5ee;
}

.feature-card h2 {
  margin: 1px 0 5px;
  font-size: 14px;
  font-weight: 600;
}

.feature-card p {
  margin: 0;
  color: var(--muted);
  font-size: 12px;
  line-height: 1.55;
}

.home-advanced-link {
  display: flex;
  width: fit-content;
  align-items: center;
  gap: 5px;
  margin: 24px auto 0;
  color: var(--primary-dark);
  font-size: 13px;
  font-weight: 600;
  text-decoration: none;
}

.home-advanced-link:hover {
  color: var(--primary);
  text-decoration: underline;
}

.home-advanced-link .material-symbols-outlined {
  font-size: 17px;
}

@media (max-width: 760px) {
  .home-main {
    width: min(100% - 32px, 560px);
    padding-top: 56px;
  }

  .features {
    grid-template-columns: 1fr;
    gap: 10px;
    margin-top: 42px;
  }

  .feature-card {
    min-height: auto;
    padding: 16px;
  }
}
</style>
