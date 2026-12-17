<script setup>
/**
 * One Sunday, both services. Whoever leads worship that day (morning, evening or
 * both) changes either lineup here; after the service they mark late/absent.
 * Music Team Leader / Admin see the same sheet and can also change the leads.
 */
import { computed, onMounted, ref } from "vue";
import { call } from "@/composables/useFrappeApi";
import { useSessionStore } from "@/stores/session";
import { toastError } from "@/composables/useMusicToasts";
import { fmtLongDate, fmtTime } from "@/utils/musicFormat";
import MusicSheet from "@/components/music/MusicSheet.vue";
import SlotStatus from "@/components/music/SlotStatus.vue";
import AssignSheet from "@/components/music/AssignSheet.vue";
import MusicAvatar from "@/components/MusicAvatar.vue";

const props = defineProps({ date: { type: String, required: true } });
const emit = defineEmits(["close", "changed"]);
const API = "church_management.api.music_schedule.";
const session = useSessionStore();

const day = ref(null);
const loading = ref(true);
const assigning = ref(null);
const busy = ref("");

async function load() {
  try {
    day.value = await call(API + "get_day", { sunday_date: props.date });
  } catch (e) {
    toastError(e);
  } finally {
    loading.value = false;
  }
}
onMounted(load);

const isPast = computed(() => day.value?.services?.[0]?.is_past);
const canChange = (sl) => !isPast.value && (sl.role !== "Worship Lead" || session.isLeader) && sl.member !== session.churchMember;

function open(svc, sl) {
  if (!canChange(sl)) return;
  assigning.value = { date: svc.date, service: svc.service, time: svc.time, role: sl.role, slot_no: sl.slot_no, label: sl.label, member: sl.member };
}

const ATTEND = [
  { id: "present", label: "On time", on: "bg-emerald-600 text-white", off: "text-emerald-700 hover:bg-emerald-50" },
  { id: "late", label: "Late", on: "bg-amber-500 text-white", off: "text-amber-700 hover:bg-amber-50" },
  { id: "no_show", label: "Absent", on: "bg-rose-600 text-white", off: "text-rose-700 hover:bg-rose-50" },
];
async function attend(svc, sl, outcome) {
  busy.value = svc.key + sl.role + sl.slot_no;
  try {
    if (sl.attendance === outcome) {
      await call(API + "clear_attendance", { member: sl.member, sunday_date: svc.date, service_time: svc.service });
      sl.attendance = null;
    } else {
      await call(API + "log_attendance", { member: sl.member, sunday_date: svc.date, service_time: svc.service, outcome, music_role: sl.role });
      sl.attendance = outcome;
    }
    emit("changed");
  } catch (e) {
    toastError(e);
  } finally {
    busy.value = "";
  }
}
</script>

<template>
  <MusicSheet
    eyebrow="Sunday lineup"
    :title="fmtLongDate(date)"
    :subtitle="isPast ? 'Mark anyone who came late or was absent.' : 'Tap someone to change or remove them, or an open slot to fill it.'"
    size="xl"
    @close="emit('close')"
  >
    <div v-if="loading" class="py-10 text-center text-sm text-stone-500">Loading the lineup…</div>
    <div v-else-if="day" class="grid gap-4 md:grid-cols-2">
      <div v-for="svc in day.services" :key="svc.key">
        <p class="text-[11px] font-bold uppercase tracking-[0.14em]" :class="svc.service === 'Morning' ? 'text-rose-700' : 'text-stone-600'">{{ svc.service }} · {{ fmtTime(svc.time) }}</p>
        <ul class="mt-2 space-y-1.5">
          <li v-for="sl in svc.slots" :key="sl.role + sl.slot_no">
            <div
              class="flex items-center gap-2.5 rounded-2xl p-2 pr-3 ring-1 transition"
              :class="[
                sl.member ? 'bg-stone-50/80 ring-stone-100' : 'bg-rose-50/40 ring-transparent border-2 border-dashed border-rose-200',
                canChange(sl) ? 'cursor-pointer hover:bg-white hover:shadow-sm hover:ring-rose-200' : '',
              ]"
              :role="canChange(sl) ? 'button' : undefined"
              :tabindex="canChange(sl) ? 0 : undefined"
              @click="open(svc, sl)"
              @keydown.enter="open(svc, sl)"
            >
              <MusicAvatar v-if="sl.member" :id="sl.member" :name="sl.member_name" :size="30" />
              <span v-else class="flex h-[30px] w-[30px] shrink-0 items-center justify-center rounded-full border-2 border-dashed border-rose-300 text-rose-400">+</span>
              <span class="min-w-0 flex-1">
                <span class="block text-[10px] font-bold uppercase tracking-wide text-stone-500">{{ sl.label }}</span>
                <span class="flex items-center gap-1.5 truncate text-sm font-semibold" :class="sl.member ? 'text-stone-900' : 'text-rose-700'">
                  {{ sl.member === session.churchMember ? "You" : sl.member ? sl.member_name : "Open" }}
                  <span v-if="sl.member && day.members[sl.member]?.away && !isPast" class="text-[10px] font-bold text-rose-700">· away</span>
                  <span v-else-if="sl.member && day.members[sl.member]?.needs_rest && !isPast" class="h-1.5 w-1.5 rounded-full bg-amber-500" title="Needs rest" />
                </span>
              </span>
              <template v-if="isPast">
                <span v-if="sl.member && sl.member !== session.churchMember" class="flex shrink-0 gap-0.5 rounded-xl bg-white p-0.5 ring-1 ring-stone-200" @click.stop>
                  <button
                    v-for="a in ATTEND" :key="a.id"
                    class="rounded-lg px-2 py-1 text-[11px] font-bold transition disabled:opacity-50"
                    :class="sl.attendance === a.id ? a.on : a.off"
                    :aria-pressed="sl.attendance === a.id"
                    :disabled="busy === svc.key + sl.role + sl.slot_no"
                    @click="attend(svc, sl, a.id)"
                  >{{ a.label }}</button>
                </span>
              </template>
              <template v-else>
                <SlotStatus v-if="sl.member" :status="sl.status" size="xs" />
                <span v-if="canChange(sl)" class="text-xs font-bold text-rose-700">{{ sl.member ? "Change" : "Assign" }}</span>
              </template>
            </div>
          </li>
        </ul>
      </div>
    </div>
    <p v-if="day && !isPast && !session.isLeader" class="mt-4 text-xs text-stone-500">
      Only a Music Team Leader can change who leads worship.
    </p>
  </MusicSheet>

  <AssignSheet v-if="assigning" :item="assigning" @close="assigning = null" @done="load(); emit('changed')" />
</template>
