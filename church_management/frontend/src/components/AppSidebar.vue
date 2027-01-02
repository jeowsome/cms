<script setup>
import ViewAsSheet from "@/components/ViewAsSheet.vue";
import { ref, computed, watch } from "vue";
import { RouterLink, useRoute, useRouter } from "vue-router";
import { useSessionStore } from "@/stores/session";
import { useMusicBadges } from "@/stores/musicBadges";
import { calendarYear, excelUrl } from "@/composables/useCalendarYear";

const route = useRoute();
const router = useRouter();
const session = useSessionStore();
// Music pages' "new update" counts (the music header keeps them fresh).
const badges = useMusicBadges();
const musicUpdates = computed(() => (session.hasMusicAccess ? Object.values(badges.counts).reduce((n, c) => n + (c || 0), 0) : 0));
// On the music pages the tabs show their own counts.
const badgeOf = (item) => (item.basePath === "/music" && !isLinkActive(item) ? musicUpdates.value : 0);
watch(() => session.hasMusicAccess, (ok) => { if (ok) badges.refresh(); }, { immediate: true });
const collapsed = ref(false);

const navItems = computed(() => {
  const items = [];

  // Church calendar — everyone signed in; GPOA — planners.
  if (session.hasPlanningAccess) {
    items.push({
      label: "Calendar", icon: "calendar",
      children: [
        { label: "Church Calendar", to: "/calendar", exclude: "/calendar/log" },
        ...(session.isPlanningAdmin ? [{ label: "Change Log", to: "/calendar/log" }] : []),
        { label: `Download Excel ${calendarYear.value}`, href: excelUrl(calendarYear.value) },
      ],
    });
  } else items.push({ label: "Calendar", to: "/calendar", icon: "calendar" });
  if (session.hasPlanningAccess) {
    items.push({
      label: "GPOA", icon: "clipboard", basePath: "/gpoa",
      children: [
        { label: "Plan", to: "/gpoa", exclude: ["/gpoa/regular", "/gpoa/report"] },
        { label: "Regular Activities", to: "/gpoa/regular" },
        { label: "Budget Report", to: "/gpoa/report" },
      ],
    });
  }

  // Finance area — Finance Team and Admin only.
  if (session.hasFinanceAccess) {
    items.push({
      label: "Collections", icon: "inbox",
      children: [
        { label: "Collections", to: "/collections" },
        { label: "Fund Summary", to: "/fund-summary" },
        { label: "Year Opening", to: "/year-opening" },
        { label: "Cash on Hand", to: "/cash-on-hand" },
      ],
    });
    items.push({
      label: "Disbursements", icon: "wallet",
      children: [
        { label: "Disbursements", to: "/disbursements" },
        { label: "Overdue Review", to: "/overdue" },
        { label: "Creditors", to: "/creditors" },
        { label: "Templates", to: "/templates" },
      ],
    });
    items.push({
      label: "White Gift", icon: "gift", basePath: "/white-gift",
      children: [
        { label: "Collections", to: "/white-gift", exclude: "/white-gift/projects" },
        { label: "White Gift Projects", to: "/white-gift/projects" },
      ],
    });
    items.push({ label: "Finance Report", to: "/finance-report", icon: "chart" });
    items.push({ label: "Audit Log", to: "/audit-log", icon: "shield" });
    items.push({ label: "Members", to: "/members", icon: "users" });
  }
  if (session.isAdmin) items.push({ label: "Envelope Requests", to: "/envelope-requests", icon: "inbox" });

  // Donations — department users, Pasig Admin sees all departments.
  if (session.hasDonationAccess) {
    items.push({ label: "Donations", to: "/donations", icon: "gift" });
  }

  // Role assignments — Music Team Leader, Donation Admin (Pasig Admin) and Admin.
  if (session.isLeader || session.isDonationAdmin) {
    items.push({ label: "Role Assignments", to: "/admin/roles", icon: "shield" });
  }

  // Music Team area — only for users with at least one music role (or admin).
  if (!session.hasMusicAccess) return items;

  // One link: the tabs on top of every music page open the rest.
  items.push({ label: "Music Team", to: session.isLeader ? "/music/lineup" : "/music/me", icon: "music", basePath: "/music" });

  return items;
});

async function logout() { await session.logout(); router.replace("/login"); }

// Groups open by themselves when one of their pages is shown
const expanded = ref({});
const viewAs = ref(false);
watch(
  () => route.path,
  () => {
    for (const item of navItems.value) {
      if (item.children && isGroupActive(item)) expanded.value[item.label] = true;
    }
  },
  { immediate: true },
);

function isActive(path, exclude) {
  if (!path) return false; // a download, not a page
  for (const ex of [].concat(exclude || [])) {
    if (route.path === ex || route.path.startsWith(ex + "/")) return false;
  }
  return route.path === path || route.path.startsWith(path + "/");
}
function isLinkActive(item) {
  return isActive(item.basePath || item.to);
}
function isGroupActive(item) {
  if (item.basePath && route.path.startsWith(item.basePath)) return true;
  return (item.children || []).some((c) => isActive(c.to, c.exclude));
}
function toggle(label) {
  expanded.value[label] = !expanded.value[label];
}
</script>

<template>
  <aside
    class="bg-white border-r border-gray-200 flex flex-col transition-all duration-200 shrink-0"
    :class="collapsed ? 'w-16' : 'w-56'"
  >
    <!-- Logo -->
    <div class="h-14 flex items-center px-4 border-b border-gray-100 shrink-0">
      <div class="flex items-center gap-2.5 overflow-hidden">
        <div class="w-8 h-8 rounded-lg bg-brand-600 flex items-center justify-center text-white font-bold text-sm shrink-0">
          J
        </div>
        <span v-if="!collapsed" class="font-semibold text-gray-800 truncate text-sm">JBC CMS</span>
      </div>
    </div>

    <!-- Nav -->
    <nav class="flex-1 py-3 px-2 space-y-0.5 overflow-y-auto">
      <template v-for="item in navItems" :key="item.label">
        <!-- Leaf link -->
        <RouterLink
          v-if="!item.children"
          :to="item.to"
          :title="collapsed ? item.label : undefined"
          class="relative flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors"
          :class="
            isLinkActive(item)
              ? 'bg-brand-50 text-brand-700'
              : 'text-gray-600 hover:bg-gray-50 hover:text-gray-900'
          "
        >
          <svg class="w-5 h-5 shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24" stroke-width="1.5">
            <path
              v-if="item.icon === 'inbox'"
              stroke-linecap="round" stroke-linejoin="round"
              d="M2.25 13.5h3.86a2.25 2.25 0 0 1 2.012 1.244l.256.512a2.25 2.25 0 0 0 2.013 1.244h3.218a2.25 2.25 0 0 0 2.013-1.244l.256-.512a2.25 2.25 0 0 1 2.013-1.244h3.859m-19.5.338V18a2.25 2.25 0 0 0 2.25 2.25h15A2.25 2.25 0 0 0 21.75 18v-4.162c0-.224-.034-.447-.1-.661l-2.074-6.742a2.25 2.25 0 0 0-2.15-1.588H6.574a2.25 2.25 0 0 0-2.15 1.588l-2.075 6.742a2.25 2.25 0 0 0-.1.661Z"
            />
            <path
              v-else-if="item.icon === 'wallet'"
              stroke-linecap="round" stroke-linejoin="round"
              d="M21 12a2.25 2.25 0 0 0-2.25-2.25H15a3 3 0 1 1-6 0H5.25A2.25 2.25 0 0 0 3 12m18 0v6a2.25 2.25 0 0 1-2.25 2.25H5.25A2.25 2.25 0 0 1 3 18v-6m18 0V9M3 12V9m18 0a2.25 2.25 0 0 0-2.25-2.25H5.25A2.25 2.25 0 0 0 3 9m18 0V6a2.25 2.25 0 0 0-2.25-2.25H5.25A2.25 2.25 0 0 0 3 6v3"
            />
            <path
              v-else-if="item.icon === 'layers'"
              stroke-linecap="round" stroke-linejoin="round"
              d="M6.429 9.75 2.25 12l4.179 2.25m0-4.5 5.571 3 5.571-3m-11.142 0L2.25 7.5 12 2.25l9.75 5.25-4.179 2.25m0 0L21.75 12l-4.179 2.25m0 0 4.179 2.25L12 21.75 2.25 16.5l4.179-2.25m11.142 0-5.571 3-5.571-3"
            />
            <path
              v-else-if="item.icon === 'music'"
              stroke-linecap="round" stroke-linejoin="round"
              d="M9 9l10.5-3m0 6.553v3.75a2.25 2.25 0 0 1-1.632 2.163l-1.32.377a1.803 1.803 0 1 1-.99-3.467l2.31-.66a2.25 2.25 0 0 0 1.632-2.163zm0 0V2.25L9 5.25v10.303m0 0v3.75a2.25 2.25 0 0 1-1.632 2.163l-1.32.377a1.803 1.803 0 0 1-.99-3.467l2.31-.66A2.25 2.25 0 0 0 9 15.553z"
            />
            <path
              v-else-if="item.icon === 'users'"
              stroke-linecap="round" stroke-linejoin="round"
              d="M15 19.128a9.38 9.38 0 0 0 2.625.372 9.337 9.337 0 0 0 4.121-.952 4.125 4.125 0 0 0-7.533-2.493M15 19.128v-.003c0-1.113-.285-2.16-.786-3.07M15 19.128v.106A12.318 12.318 0 0 1 8.624 21c-2.331 0-4.512-.645-6.374-1.766l-.001-.109a6.375 6.375 0 0 1 11.964-3.07M12 6.375a3.375 3.375 0 1 1-6.75 0 3.375 3.375 0 0 1 6.75 0Zm8.25 2.25a2.625 2.625 0 1 1-5.25 0 2.625 2.625 0 0 1 5.25 0Z"
            />
            <path
              v-else-if="item.icon === 'gift'"
              stroke-linecap="round" stroke-linejoin="round"
              d="M21 11.25v8.25a1.5 1.5 0 0 1-1.5 1.5H4.5a1.5 1.5 0 0 1-1.5-1.5v-8.25M12 4.875A2.625 2.625 0 1 0 9.375 7.5H12m0-2.625V7.5m0-2.625A2.625 2.625 0 1 1 14.625 7.5H12m0 0V21m-8.625-9.75h18c.621 0 1.125-.504 1.125-1.125v-1.5c0-.621-.504-1.125-1.125-1.125h-18c-.621 0-1.125.504-1.125 1.125v1.5c0 .621.504 1.125 1.125 1.125Z"
            />
            <path
              v-else-if="item.icon === 'calendar'"
              stroke-linecap="round" stroke-linejoin="round"
              d="M6.75 3v2.25M17.25 3v2.25M3 18.75V7.5a2.25 2.25 0 0 1 2.25-2.25h13.5A2.25 2.25 0 0 1 21 7.5v11.25m-18 0A2.25 2.25 0 0 0 5.25 21h13.5A2.25 2.25 0 0 0 21 18.75m-18 0v-7.5A2.25 2.25 0 0 1 5.25 9h13.5A2.25 2.25 0 0 1 21 11.25v7.5"
            />
            <path
              v-else-if="item.icon === 'clipboard'"
              stroke-linecap="round" stroke-linejoin="round"
              d="M9 12h3.75M9 15h3.75M9 18h3.75m3 .75H18a2.25 2.25 0 0 0 2.25-2.25V6.108c0-1.135-.845-2.098-1.976-2.192a48.424 48.424 0 0 0-1.123-.08m-5.801 0c-.065.21-.1.433-.1.664 0 .414.336.75.75.75h4.5a.75.75 0 0 0 .75-.75 2.25 2.25 0 0 0-.1-.664m-5.8 0A2.251 2.251 0 0 1 13.5 2.25H15c1.012 0 1.867.668 2.15 1.586m-5.8 0c-.376.023-.75.05-1.124.08C9.095 4.01 8.25 4.973 8.25 6.108V8.25m0 0H4.875c-.621 0-1.125.504-1.125 1.125v11.25c0 .621.504 1.125 1.125 1.125h9.75c.621 0 1.125-.504 1.125-1.125V9.375c0-.621-.504-1.125-1.125-1.125H8.25ZM6.75 12h.008v.008H6.75V12Zm0 3h.008v.008H6.75V15Zm0 3h.008v.008H6.75V18Z"
            />
            <path
              v-else-if="item.icon === 'chart'"
              stroke-linecap="round" stroke-linejoin="round"
              d="M3 13.125C3 12.504 3.504 12 4.125 12h2.25c.621 0 1.125.504 1.125 1.125v6.75C7.5 20.496 6.996 21 6.375 21h-2.25A1.125 1.125 0 0 1 3 19.875v-6.75ZM9.75 8.625c0-.621.504-1.125 1.125-1.125h2.25c.621 0 1.125.504 1.125 1.125v11.25c0 .621-.504 1.125-1.125 1.125h-2.25a1.125 1.125 0 0 1-1.125-1.125V8.625ZM16.5 4.125c0-.621.504-1.125 1.125-1.125h2.25C20.496 3 21 3.504 21 4.125v15.75c0 .621-.504 1.125-1.125 1.125h-2.25a1.125 1.125 0 0 1-1.125-1.125V4.125Z"
            />
            <path
              v-else-if="item.icon === 'shield'"
              stroke-linecap="round" stroke-linejoin="round"
              d="M9 12.75 11.25 15 15 9.75M21 12c0 5.25-4.5 9-9 9s-9-3.75-9-9c0-1.286.27-2.508.756-3.61.5-1.13 1.95-1.39 3.034-.799C8.107 8.222 9.946 9 12 9c2.054 0 3.893-.778 5.21-2.41 1.084-.59 2.534-.33 3.034.8C20.73 9.49 21 10.713 21 12Z"
            />
          </svg>
          <span v-if="!collapsed" class="truncate">{{ item.label }}</span>
          <span
            v-if="badgeOf(item)"
            class="inline-flex min-w-[18px] items-center justify-center rounded-full bg-rose-600 px-1.5 text-[10px] font-bold leading-[18px] text-white"
            :class="collapsed ? 'absolute right-0.5 top-0.5' : 'ml-auto'"
            :aria-label="`${badgeOf(item)} new`"
          >{{ badgeOf(item) > 9 ? "9+" : badgeOf(item) }}</span>
        </RouterLink>

        <!-- Group with children -->
        <div v-else>
          <button
            :title="collapsed ? item.label : undefined"
            @click="collapsed ? router.push(item.children[0].to) : toggle(item.label)"
            class="w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors"
            :class="
              isGroupActive(item)
                ? 'bg-brand-50 text-brand-700'
                : 'text-gray-600 hover:bg-gray-50 hover:text-gray-900'
            "
          >
            <svg class="w-5 h-5 shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24" stroke-width="1.5">
              <path
                v-if="item.icon === 'calendar'"
                stroke-linecap="round" stroke-linejoin="round"
                d="M6.75 3v2.25M17.25 3v2.25M3 18.75V7.5a2.25 2.25 0 0 1 2.25-2.25h13.5A2.25 2.25 0 0 1 21 7.5v11.25m-18 0A2.25 2.25 0 0 0 5.25 21h13.5A2.25 2.25 0 0 0 21 18.75m-18 0v-7.5A2.25 2.25 0 0 1 5.25 9h13.5A2.25 2.25 0 0 1 21 11.25v7.5"
              />
              <path
                v-else-if="item.icon === 'clipboard'"
                stroke-linecap="round" stroke-linejoin="round"
                d="M9 12h3.75M9 15h3.75M9 18h3.75m3 .75H18a2.25 2.25 0 0 0 2.25-2.25V6.108c0-1.135-.845-2.098-1.976-2.192a48.424 48.424 0 0 0-1.123-.08m-5.801 0c-.065.21-.1.433-.1.664 0 .414.336.75.75.75h4.5a.75.75 0 0 0 .75-.75 2.25 2.25 0 0 0-.1-.664m-5.8 0A2.251 2.251 0 0 1 13.5 2.25H15c1.012 0 1.867.668 2.15 1.586m-5.8 0c-.376.023-.75.05-1.124.08C9.095 4.01 8.25 4.973 8.25 6.108V8.25m0 0H4.875c-.621 0-1.125.504-1.125 1.125v11.25c0 .621.504 1.125 1.125 1.125h9.75c.621 0 1.125-.504 1.125-1.125V9.375c0-.621-.504-1.125-1.125-1.125H8.25ZM6.75 12h.008v.008H6.75V12Zm0 3h.008v.008H6.75V15Zm0 3h.008v.008H6.75V18Z"
              />
              <path
                v-else-if="item.icon === 'gift'"
                stroke-linecap="round" stroke-linejoin="round"
                d="M21 11.25v8.25a1.5 1.5 0 0 1-1.5 1.5H4.5a1.5 1.5 0 0 1-1.5-1.5v-8.25M12 4.875A2.625 2.625 0 1 0 9.375 7.5H12m0-2.625V7.5m0-2.625A2.625 2.625 0 1 1 14.625 7.5H12m0 0V21m-8.625-9.75h18c.621 0 1.125-.504 1.125-1.125v-1.5c0-.621-.504-1.125-1.125-1.125h-18c-.621 0-1.125.504-1.125 1.125v1.5c0 .621.504 1.125 1.125 1.125Z"
              />
              <path
                v-else-if="item.icon === 'inbox'"
                stroke-linecap="round" stroke-linejoin="round"
                d="M2.25 13.5h3.86a2.25 2.25 0 0 1 2.012 1.244l.256.512a2.25 2.25 0 0 0 2.013 1.244h3.218a2.25 2.25 0 0 0 2.013-1.244l.256-.512a2.25 2.25 0 0 1 2.013-1.244h3.859m-19.5.338V18a2.25 2.25 0 0 0 2.25 2.25h15A2.25 2.25 0 0 0 21.75 18v-4.162c0-.224-.034-.447-.1-.661l-2.074-6.742a2.25 2.25 0 0 0-2.15-1.588H6.574a2.25 2.25 0 0 0-2.15 1.588l-2.075 6.742a2.25 2.25 0 0 0-.1.661Z"
              />
              <path
                v-else-if="item.icon === 'wallet'"
                stroke-linecap="round" stroke-linejoin="round"
                d="M21 12a2.25 2.25 0 0 0-2.25-2.25H15a3 3 0 1 1-6 0H5.25A2.25 2.25 0 0 0 3 12m18 0v6a2.25 2.25 0 0 1-2.25 2.25H5.25A2.25 2.25 0 0 1 3 18v-6m18 0V9M3 12V9m18 0a2.25 2.25 0 0 0-2.25-2.25H5.25A2.25 2.25 0 0 0 3 9m18 0V6a2.25 2.25 0 0 0-2.25-2.25H5.25A2.25 2.25 0 0 0 3 6v3"
              />
            </svg>
            <span v-if="!collapsed" class="truncate flex-1 text-left">{{ item.label }}</span>
            <svg
              v-if="!collapsed"
              class="w-3.5 h-3.5 shrink-0 transition-transform text-gray-400"
              :class="expanded[item.label] ? 'rotate-90' : ''"
              fill="none" stroke="currentColor" viewBox="0 0 24 24" stroke-width="2"
            >
              <path stroke-linecap="round" stroke-linejoin="round" d="M9 5l7 7-7 7" />
            </svg>
          </button>

          <div
            v-if="!collapsed && expanded[item.label]"
            class="mt-0.5 ml-3 pl-3 border-l border-gray-200 space-y-0.5"
          >
            <component
              :is="child.href ? 'a' : RouterLink"
              v-for="child in item.children"
              :key="child.to || child.href"
              v-bind="child.href ? { href: child.href } : { to: child.to }"
              class="flex items-center gap-2 px-3 py-2 rounded-lg text-[13px] font-medium transition-colors"
              :class="
                isActive(child.to, child.exclude)
                  ? 'bg-brand-50 text-brand-700'
                  : 'text-gray-500 hover:bg-gray-50 hover:text-gray-900'
              "
            >
              <span class="w-1 h-1 rounded-full shrink-0"
                    :class="isActive(child.to, child.exclude) ? 'bg-brand-500' : 'bg-gray-300'" />
              <span class="truncate">{{ child.label }}</span>
            </component>
          </div>
        </div>
      </template>
    </nav>

    <!-- Account footer -->
    <div v-if="!collapsed" class="px-3 py-2 border-t border-gray-100 text-[11px] text-gray-500 truncate">
      <div class="font-semibold text-gray-700 truncate">{{ session.user }}</div>
      <button v-if="session.user === 'Administrator'" class="mt-1 mr-3 text-gray-600 hover:underline font-semibold" @click="viewAs = true">View as…</button>
      <button @click="logout" class="mt-1 text-rose-700 hover:underline font-semibold">Sign out</button>
    </div>

    <ViewAsSheet v-if="viewAs" @close="viewAs = false" />

    <!-- Collapse toggle -->
    <button
      @click="collapsed = !collapsed"
      class="h-10 flex items-center justify-center border-t border-gray-100 text-gray-400 hover:text-gray-600 transition-colors shrink-0"
    >
      <svg
        class="w-4 h-4 transition-transform"
        :class="collapsed ? 'rotate-180' : ''"
        fill="none" stroke="currentColor" viewBox="0 0 24 24"
      >
        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 19l-7-7 7-7" />
      </svg>
    </button>
  </aside>
</template>
