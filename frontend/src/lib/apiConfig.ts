import { Capacitor } from "@capacitor/core"

const configured = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.trim().replace(/\/$/, "")

const EMULATOR_API_BASE = "http://10.0.2.2:8000"
const WEB_API_BASE = "http://localhost:8000"

export const API_BASE = configured || (Capacitor.isNativePlatform() ? EMULATOR_API_BASE : WEB_API_BASE)
