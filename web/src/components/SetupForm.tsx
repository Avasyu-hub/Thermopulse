import { useState } from "react";
import { createHome } from "../api";
import type { Heater, HeaterType, Home, Room, Sleeper } from "../types";

interface Props {
  onClose: () => void;
  onCreated: (homeId: string, alerts?: string, email?: string) => void;
}

const slug = (s: string) => s.toLowerCase().trim().replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "");
const FUEL: HeaterType[] = ["gas", "kerosene", "wood", "unknown"];

interface RoomDraft {
  name: string;
  sleeper: Sleeper;
  heaterType: HeaterType;
  vented: "yes" | "no" | "unknown";
  powerW: string;
  runsUntil: string;
  windows: string;
}

const emptyRoom = (): RoomDraft => ({
  name: "", sleeper: "none", heaterType: "none", vented: "unknown", powerW: "", runsUntil: "", windows: "1",
});

/** Minimal "Add a home" form → POST /homes (CONTRACT §2). */
export default function SetupForm({ onClose, onCreated }: Props) {
  const [name, setName] = useState("");
  const [lat, setLat] = useState("");
  const [lon, setLon] = useState("");
  const [email, setEmail] = useState("");
  const [alert, setAlert] = useState("16");
  const [budget, setBudget] = useState("2000");
  const [coAlarm, setCoAlarm] = useState(false);
  const [rooms, setRooms] = useState<RoomDraft[]>([{ ...emptyRoom(), sleeper: "elderly" }]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const setRoom = (i: number, patch: Partial<RoomDraft>) =>
    setRooms((rs) => rs.map((r, j) => (j === i ? { ...r, ...patch } : r)));

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    if (!name || !lat || !lon || rooms.some((r) => !r.name)) {
      setError("Fill in the home name, location and every room name.");
      return;
    }
    const builtRooms: Room[] = rooms.map((r) => {
      const heater: Heater = {
        type: r.heaterType,
        vented: FUEL.includes(r.heaterType) ? (r.vented === "yes" ? true : r.vented === "no" ? false : null) : null,
        power_w: r.powerW ? Number(r.powerW) : null,
        runs_until: r.runsUntil || null,
      };
      return { room_id: slug(r.name), name: r.name, sleeper: r.sleeper, heater, window_count: Number(r.windows) || 0 };
    });
    const home: Home = {
      home_id: `${slug(name)}_${Date.now().toString(36)}`,
      display_name: name,
      lat: Number(lat),
      lon: Number(lon),
      timezone: "Asia/Kolkata",
      caregiver_email: email,
      alert_level_c: Number(alert),
      budget_inr: Number(budget),
      co_alarm_present: coAlarm,
      rooms: builtRooms,
      is_demo: false,
      data_label: "real",
    };
    setBusy(true);
    try {
      const res = await createHome(home);
      onCreated(res.home_id, res.alerts, home.caregiver_email);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="drawer-backdrop center" onClick={onClose}>
      <form className="modal" onClick={(e) => e.stopPropagation()} onSubmit={submit}>
        <div className="drawer-head">
          <h3>Add a home</h3>
          <button type="button" className="close" onClick={onClose} aria-label="Close">×</button>
        </div>

        <div className="form-grid">
          <label>Home name<input value={name} onChange={(e) => setName(e.target.value)} placeholder="Dadi's home" /></label>
          <label>Caregiver email<input type="email" value={email} onChange={(e) => setEmail(e.target.value)} /></label>
          <label>Latitude<input inputMode="decimal" value={lat} onChange={(e) => setLat(e.target.value)} placeholder="22.5726" /></label>
          <label>Longitude<input inputMode="decimal" value={lon} onChange={(e) => setLon(e.target.value)} placeholder="88.3639" /></label>
          <label>Alert level °C<input inputMode="decimal" value={alert} onChange={(e) => setAlert(e.target.value)} /></label>
          <label>Budget ₹<input inputMode="numeric" value={budget} onChange={(e) => setBudget(e.target.value)} /></label>
          <label className="check"><input type="checkbox" checked={coAlarm} onChange={(e) => setCoAlarm(e.target.checked)} />CO alarm present</label>
        </div>

        {rooms.map((r, i) => (
          <fieldset key={i} className="room-fs">
            <legend>Room {i + 1}</legend>
            <div className="form-grid">
              <label>Name<input value={r.name} onChange={(e) => setRoom(i, { name: e.target.value })} placeholder="Bedroom" /></label>
              <label>Who sleeps here
                <select value={r.sleeper} onChange={(e) => setRoom(i, { sleeper: e.target.value as Sleeper })}>
                  <option value="elderly">Elderly</option><option value="baby">Baby</option>
                  <option value="adult">Adult</option><option value="none">Nobody</option>
                </select>
              </label>
              <label>Heater
                <select value={r.heaterType} onChange={(e) => setRoom(i, { heaterType: e.target.value as HeaterType })}>
                  {["none", "electric", "gas", "kerosene", "charcoal", "wood", "unknown"].map((t) => <option key={t} value={t}>{t}</option>)}
                </select>
              </label>
              {FUEL.includes(r.heaterType) && (
                <label>Vented outside?
                  <select value={r.vented} onChange={(e) => setRoom(i, { vented: e.target.value as RoomDraft["vented"] })}>
                    <option value="unknown">Don't know</option><option value="yes">Yes</option><option value="no">No</option>
                  </select>
                </label>
              )}
              {r.heaterType !== "none" && (
                <>
                  <label>Heater power W<input inputMode="numeric" value={r.powerW} onChange={(e) => setRoom(i, { powerW: e.target.value })} /></label>
                  <label>Switched off at<input type="time" value={r.runsUntil} onChange={(e) => setRoom(i, { runsUntil: e.target.value })} /></label>
                </>
              )}
              <label>Windows<input inputMode="numeric" value={r.windows} onChange={(e) => setRoom(i, { windows: e.target.value })} /></label>
            </div>
            {rooms.length > 1 && (
              <button type="button" className="link" onClick={() => setRooms((rs) => rs.filter((_, j) => j !== i))}>Remove room</button>
            )}
          </fieldset>
        ))}

        <button type="button" className="link" onClick={() => setRooms((rs) => [...rs, emptyRoom()])}>+ Add another room</button>
        {error && <p className="error small">{error}</p>}
        <div className="modal-actions">
          <button type="button" className="btn btn-ghost" onClick={onClose}>Cancel</button>
          <button type="submit" className="btn" disabled={busy}>{busy ? "Saving…" : "Save home"}</button>
        </div>
      </form>
    </div>
  );
}
