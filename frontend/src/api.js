function formatErrors(value, path = "") {
  if (typeof value === "string") return path ? `${path}: ${value}` : value;
  if (Array.isArray(value)) {
    return value.flatMap((item, index) => {
      const childPath = item && typeof item === "object"
        ? `${path}[${index + 1}]`
        : path;
      return formatErrors(item, childPath);
    }).filter(Boolean).join("; ");
  }
  if (value && typeof value === "object") {
    return Object.entries(value).map(([key, child]) => {
      const childPath = key === "detail" && !path ? "" : (path ? `${path}.${key}` : key);
      return formatErrors(child, childPath);
    }).filter(Boolean).join("; ");
  }
  return value == null ? "" : String(value);
}

export async function api(path, { token, ...options } = {}) {
  const response = await fetch(path, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { "X-Manage-Token": token } : {}),
      ...options.headers,
    },
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const error = new Error(formatErrors(data) || `Request failed (${response.status})`);
    error.status = response.status;
    throw error;
  }
  return data;
}

export function browserTimezone() {
  return Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
}

export function formatInZone(value, zone, options) {
  return new Intl.DateTimeFormat(undefined, { timeZone: zone, ...options }).format(new Date(value));
}
