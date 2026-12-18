<script setup>
import { computed } from "vue";
import { Marked } from "marked";

/** Shows markdown text (an activity's description). Raw HTML in the text is
 * shown as text, never run, and only http(s), mailto and tel links are kept. */
const props = defineProps({
  text: { type: String, default: "" },
  compact: { type: Boolean, default: false },
});

const escape = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

const md = new Marked({
  gfm: true,
  breaks: true,
  renderer: {
    html: ({ text }) => escape(text),
    link({ href, title, tokens }) {
      const label = this.parser.parseInline(tokens);
      if (!/^(https?:|mailto:|tel:)/i.test(href || "")) return label;
      return `<a href="${escape(href)}" target="_blank" rel="noopener noreferrer"${title ? ` title="${escape(title)}"` : ""}>${label}</a>`;
    },
    image: ({ text }) => escape(text || ""),
  },
});

const html = computed(() => (props.text ? md.parse(props.text) : ""));
</script>

<template>
  <!-- eslint-disable-next-line vue/no-v-html -- built from escaped markdown above -->
  <div v-if="html" class="md-content" :class="compact ? 'md-compact' : ''" v-html="html" />
</template>
