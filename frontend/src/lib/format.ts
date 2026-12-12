export const fmtDate = (iso?: string | null) =>
  iso ? new Date(iso.length === 10 ? iso + "T12:00:00" : iso).toLocaleDateString(undefined,
    { month: "short", day: "numeric", year: "numeric" }) : "—";

export const pct = (x: number) => `${Math.round(x * 100)}%`;

export const SENSITIVITY_LABEL: Record<string, string> = {
  company: "All employees", department: "Department only", confidential: "Confidential",
  privileged: "Privileged · client matter",
};
