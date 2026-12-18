<script setup>
import { onBeforeUnmount, watch } from "vue";
import { EditorContent, useEditor } from "@tiptap/vue-3";
import StarterKit from "@tiptap/starter-kit";
import Placeholder from "@tiptap/extension-placeholder";
import { Markdown } from "@tiptap/markdown";

/** A description box that formats as you type: "- " starts a list, "1. " a
 * numbered list, "**bold**", "_italic_", "## " a heading. The value
 * (v-model) is markdown text. */
const props = defineProps({
  modelValue: { type: String, default: "" },
  placeholder: { type: String, default: "Describe the activity… Type “- ” for a list." },
  disabled: { type: Boolean, default: false },
});
const emit = defineEmits(["update:modelValue"]);

let last = props.modelValue || "";
const editor = useEditor({
  content: last,
  contentType: "markdown",
  editable: !props.disabled,
  extensions: [
    StarterKit.configure({ codeBlock: false, horizontalRule: false, link: { openOnClick: false } }),
    Markdown,
    Placeholder.configure({ placeholder: () => props.placeholder }),
  ],
  onUpdate({ editor: e }) {
    last = e.isEmpty ? "" : e.getMarkdown().trim();
    emit("update:modelValue", last);
  },
});

watch(
  () => props.modelValue,
  (v) => {
    if (!editor.value || (v || "") === last) return;
    last = v || "";
    editor.value.commands.setContent(last, { contentType: "markdown", emitUpdate: false });
  }
);
watch(
  () => props.disabled,
  (d) => editor.value?.setEditable(!d)
);
onBeforeUnmount(() => editor.value?.destroy());

const TOOLS = [
  { key: "bold", label: "B", title: "Bold", cls: "font-bold", run: (c) => c.toggleBold() },
  { key: "italic", label: "I", title: "Italic", cls: "italic", run: (c) => c.toggleItalic() },
  { key: "bulletList", label: "•", title: "Bulleted list", cls: "", run: (c) => c.toggleBulletList() },
  { key: "orderedList", label: "1.", title: "Numbered list", cls: "", run: (c) => c.toggleOrderedList() },
];
function apply(t) {
  t.run(editor.value.chain().focus()).run();
}
</script>

<template>
  <div class="md-editor rounded-xl border border-gray-200 bg-white shadow-sm focus-within:border-brand-500 focus-within:ring-2 focus-within:ring-brand-100"
       :class="disabled ? 'bg-gray-50' : ''">
    <div v-if="editor && !disabled" class="flex items-center gap-0.5 px-1.5 pt-1.5">
      <button v-for="t in TOOLS" :key="t.key" type="button" :title="t.title" :aria-label="t.title"
              :aria-pressed="editor.isActive(t.key)"
              class="w-7 h-7 rounded-md text-xs text-gray-600 hover:bg-gray-100"
              :class="[t.cls, editor.isActive(t.key) ? 'bg-gray-100 text-gray-900' : '']"
              @click="apply(t)">{{ t.label }}</button>
      <span class="ml-auto pr-1.5 text-[10px] text-gray-400 hidden sm:inline">“- ” list · **bold** · _italic_</span>
    </div>
    <EditorContent :editor="editor" class="md-content" />
  </div>
</template>
