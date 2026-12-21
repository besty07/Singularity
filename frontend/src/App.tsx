import { useEffect } from "react";
import { Route, Routes } from "react-router-dom";
import { kvGet } from "./lib/idb";
import type { Lang } from "./lib/i18n";
import { useNet } from "./store";
import Admin from "./pages/Admin";
import Crew from "./pages/Crew";
import Dispatch from "./pages/Dispatch";
import HospitalPage from "./pages/Hospital";
import Landing from "./pages/Landing";
import Track from "./pages/Track";

export default function App() {
  const { setBrowserOnline, setLang } = useNet();
  useEffect(() => {
    const on = () => setBrowserOnline(true);
    const off = () => setBrowserOnline(false);
    window.addEventListener("online", on);
    window.addEventListener("offline", off);
    void kvGet<{ lang?: Lang }>("prefs").then((p) => p?.lang && setLang(p.lang));
    return () => {
      window.removeEventListener("online", on);
      window.removeEventListener("offline", off);
    };
  }, [setBrowserOnline, setLang]);
  return (
    <Routes>
      <Route path="/" element={<Landing />} />
      <Route path="/crew" element={<Crew />} />
      <Route path="/dispatch" element={<Dispatch />} />
      <Route path="/hospital" element={<HospitalPage />} />
      <Route path="/track/:token" element={<Track />} />
      <Route path="/admin" element={<Admin />} />
      <Route path="*" element={<Landing />} />
    </Routes>
  );
}
