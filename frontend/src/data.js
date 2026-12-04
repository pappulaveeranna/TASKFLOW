export const initialProjects = [
  {
    id: "p1",
    name: "Website redesign",
    description: "A fresh look and feel for our customer-facing website.",
    color: "#5b6df8",
    icon: "✳",
    dueDate: "2026-12-18",
    members: ["AM", "JD", "SK", "MC"],
    progress: 68,
  },
  {
    id: "p2",
    name: "Mobile app launch",
    description: "Bring the TaskFlow experience to iOS and Android.",
    color: "#f49b4b",
    icon: "◈",
    dueDate: "2026-12-22",
    members: ["JD", "SK", "TR"],
    progress: 42,
  },
  {
    id: "p3",
    name: "Q4 marketing campaign",
    description: "Plan and deliver our end-of-year growth campaign.",
    color: "#24a88b",
    icon: "✦",
    dueDate: "2026-12-12",
    members: ["AM", "MC"],
    progress: 81,
  },
  {
    id: "p4",
    name: "Customer research",
    description: "Understand what our customers need most next.",
    color: "#a16be0",
    icon: "◎",
    dueDate: "2027-01-08",
    members: ["SK", "TR", "MC"],
    progress: 25,
  },
];

export const initialTasks = [
  { id: "t1", title: "Finalize homepage wireframes", projectId: "p1", projectName: "Website redesign", status: "In Progress", priority: "High", dueDate: "2026-12-04", assignee: { name: "Alex Morgan", initials: "AM", color: "#e8eaff" } },
  { id: "t2", title: "Review product photography", projectId: "p1", projectName: "Website redesign", status: "Todo", priority: "Medium", dueDate: "2026-12-06", assignee: { name: "Jamie Davis", initials: "JD", color: "#ffe8d6" } },
  { id: "t3", title: "Set up analytics events", projectId: "p2", projectName: "Mobile app launch", status: "Completed", priority: "Low", dueDate: "2026-12-01", assignee: { name: "Sam Kim", initials: "SK", color: "#d9f5ed" } },
  { id: "t4", title: "Draft launch announcement", projectId: "p3", projectName: "Q4 marketing campaign", status: "In Progress", priority: "High", dueDate: "2026-12-08", assignee: { name: "Morgan Chen", initials: "MC", color: "#f2e5ff" } },
  { id: "t5", title: "Prepare user interview guide", projectId: "p4", projectName: "Customer research", status: "Todo", priority: "Medium", dueDate: "2026-12-10", assignee: { name: "Taylor Reed", initials: "TR", color: "#ffebef" } },
  { id: "t6", title: "QA checkout experience", projectId: "p1", projectName: "Website redesign", status: "Todo", priority: "High", dueDate: "2026-12-12", assignee: { name: "Alex Morgan", initials: "AM", color: "#e8eaff" } },
  { id: "t7", title: "Create social media assets", projectId: "p3", projectName: "Q4 marketing campaign", status: "Completed", priority: "Low", dueDate: "2026-12-02", assignee: { name: "Morgan Chen", initials: "MC", color: "#f2e5ff" } },
  { id: "t8", title: "Prototype onboarding flow", projectId: "p2", projectName: "Mobile app launch", status: "In Progress", priority: "Medium", dueDate: "2026-12-15", assignee: { name: "Jamie Davis", initials: "JD", color: "#ffe8d6" } },
];

export const teamMembers = [
  { name: "Alex Morgan", initials: "AM", color: "#e8eaff", role: "Product designer" },
  { name: "Jamie Davis", initials: "JD", color: "#ffe8d6", role: "Project manager" },
  { name: "Sam Kim", initials: "SK", color: "#d9f5ed", role: "Engineering" },
  { name: "Morgan Chen", initials: "MC", color: "#f2e5ff", role: "Marketing" },
  { name: "Taylor Reed", initials: "TR", color: "#ffebef", role: "Research" },
];

export const chartData = [
  { day: "Mon", completed: 8, created: 5 },
  { day: "Tue", completed: 11, created: 7 },
  { day: "Wed", completed: 9, created: 4 },
  { day: "Thu", completed: 15, created: 8 },
  { day: "Fri", completed: 12, created: 6 },
  { day: "Sat", completed: 17, created: 9 },
  { day: "Sun", completed: 20, created: 7 },
];
