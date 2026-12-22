/** Base URL of the prediction backend, set VITE_API_URL to override. */
export const API_URL: string = (import.meta.env.VITE_API_URL || "http://127.0.0.1:8000").replace(/\/+$/, "");

/** All pools are in Brno, so one weather location is enough. */
export const BRNO = { latitude: 49.195, longitude: 16.608 };

export const TIMEZONE = "Europe/Prague";
