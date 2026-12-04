const roleLabels = {
  OWNER: "TEAM LEAD",
  TEAM_LEAD: "TEAM LEAD",
  MEMBER: "TEAM MEMBER",
};

export function formatProjectRole(role) {
  return roleLabels[role] || (role || "MEMBER").replace(/_/g, " ");
}
