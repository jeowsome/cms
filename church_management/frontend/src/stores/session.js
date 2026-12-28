import { defineStore } from "pinia";
import { ref, computed } from "vue";
import { call } from "@/composables/useFrappeApi";

export const useSessionStore = defineStore("session", () => {
  const user = ref(null);
  const roles = ref([]);
  const churchMember = ref(null);
  // Nickname (or name) and photo shown in the music header.
  const displayName = ref(null);
  const userImage = ref(null);
  // Set when the Administrator is viewing the app as this account.
  const impersonatedBy = ref(null);
  const tempPasswordPending = ref(false);
  const ready = ref(false);

  // Role flags returned by whoami(). Keep these in sync with
  // church_management/api/permissions.py role_flags().
  const flags = ref({
    is_admin: false,
    is_finance: false,
    is_music_leader: false,
    is_worship_leader: false,
    is_music_member: false,
    has_music_access: false,
    has_finance_access: false,
    has_donation_access: false,
    is_donation_admin: false,
    is_pastor: false,
    has_planning_access: false,
    is_planning_admin: false,
  });

  const isGuest = computed(() => !user.value || user.value === "Guest");
  const isAdmin = computed(() => flags.value.is_admin);
  const isFinance = computed(() => flags.value.is_finance);
  const isLeader = computed(() => flags.value.is_music_leader);
  const isWorshipLeader = computed(() => flags.value.is_worship_leader);
  // Member flag: roles that grant "music team area" access. Worship Leader and
  // Music Team Leader implicitly satisfy this; admin too.
  const isMusicMember = computed(() => flags.value.is_music_member);
  const hasMusicAccess = computed(() => flags.value.has_music_access);
  const hasFinanceAccess = computed(() => flags.value.has_finance_access);
  const hasDonationAccess = computed(() => flags.value.has_donation_access);
  const isDonationAdmin = computed(() => flags.value.is_donation_admin);
  const isPastor = computed(() => flags.value.is_pastor);
  const hasPlanningAccess = computed(() => flags.value.has_planning_access);
  const isPlanningAdmin = computed(() => flags.value.is_planning_admin);
  // True only when a user has *only* slim-member privileges and no leader role.
  const isMemberOnly = computed(
    () =>
      flags.value.is_music_member &&
      !flags.value.is_music_leader &&
      !flags.value.is_worship_leader &&
      !flags.value.is_admin
  );

  function applyWhoami(r) {
    user.value = r.user;
    roles.value = r.roles || [];
    // The Administrator viewing as someone isn't made to change their password.
    tempPasswordPending.value = !!r.temp_password_pending && !r.impersonated_by;
    churchMember.value = r.church_member || null;
    displayName.value = r.display_name || null;
    userImage.value = r.user_image || null;
    impersonatedBy.value = r.impersonated_by || null;
    flags.value = {
      is_admin: !!r.is_admin,
      is_finance: !!r.is_finance,
      is_music_leader: !!r.is_music_leader,
      is_worship_leader: !!r.is_worship_leader,
      is_music_member: !!r.is_music_member,
      has_music_access: !!r.has_music_access,
      has_finance_access: !!r.has_finance_access,
      has_donation_access: !!r.has_donation_access,
      is_donation_admin: !!r.is_donation_admin,
      is_pastor: !!r.is_pastor,
      has_planning_access: !!r.has_planning_access,
      is_planning_admin: !!r.is_planning_admin,
    };
  }

  function reset() {
    user.value = "Guest";
    roles.value = [];
    churchMember.value = null;
    displayName.value = null;
    userImage.value = null;
    impersonatedBy.value = null;
    tempPasswordPending.value = false;
    flags.value = {
      is_admin: false,
      is_finance: false,
      is_music_leader: false,
      is_worship_leader: false,
      is_music_member: false,
      has_music_access: false,
      has_finance_access: false,
      has_donation_access: false,
      is_donation_admin: false,
      is_pastor: false,
      has_planning_access: false,
      is_planning_admin: false,
    };
  }

  async function refresh() {
    try {
      const r = await call("church_management.api.music_team.whoami");
      applyWhoami(r);
    } catch (e) {
      // Transient failures (server restarting, network blip) must not wipe an
      // authenticated session's nav; only an explicit auth rejection — or
      // never having been authenticated — resets to guest.
      if (e.status === 401 || e.status === 403 || !user.value || user.value === "Guest") {
        reset();
      }
    } finally {
      ready.value = true;
    }
    return { user: user.value, roles: roles.value };
  }

  async function login(email, password) {
    const r = await call("church_management.api.music_team.login", { email, password });
    // login returns roles + temp flag but not the full role-flag set; refresh
    // afterwards so we always have the canonical permission view.
    user.value = r.user;
    roles.value = r.roles || [];
    tempPasswordPending.value = !!r.temp_password_pending;
    await refresh();
    return r;
  }

  async function logout() {
    // Signing out stops this device's music team notifications (the next
    // person to sign in here shouldn't get them).
    try {
      const { turnOffPush } = await import("@/pwa");
      await turnOffPush();
    } catch {}
    try {
      await call("church_management.api.music_team.logout");
    } catch {}
    reset();
  }

  function landingRoute() {
    if (tempPasswordPending.value) return "/music/change-password";
    // Priority: admin → music tools (lineup) ; worship leader → worship plan ;
    // music leader → registrations queue ; member-only → personal profile ;
    // finance-only → disbursements.
    if (flags.value.is_admin) return "/music/lineup";
    if (flags.value.is_music_leader) return "/music/lineup";
    if (flags.value.is_worship_leader) return "/music/me";
    if (flags.value.is_music_member) return "/music/me";
    if (flags.value.is_finance) return "/disbursements";
    if (flags.value.has_donation_access) return "/donations";
    if (flags.value.has_planning_access) return "/calendar";
    return "/login";
  }

  return {
    user, roles, churchMember, displayName, userImage, impersonatedBy, tempPasswordPending, ready, flags,
    isGuest, isAdmin, isFinance, isLeader, isWorshipLeader, isMusicMember,
    isMemberOnly, hasMusicAccess, hasFinanceAccess, hasDonationAccess, isDonationAdmin,
    isPastor, hasPlanningAccess, isPlanningAdmin,
    refresh, login, logout, landingRoute,
  };
});
