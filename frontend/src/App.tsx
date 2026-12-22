import { useEffect } from "react";
import { Route, Routes } from "react-router-dom";
import { useNet } from "./store";
import Admin from "./pages/Admin";
import Crew from "./pages/Crew";
import Dispatch from "./pages/Dispatch";
import HospitalPage from "./pages/Hospital";
import Landing from "./pages/Landing";
import Track from "./pages/Track";

export default function App() {
  const { setBrowserOnline } = useNet();
  useEffect(() => {
    const on = () => setBrowserOnline(true);
    const off = () => setBrowserOnline(false);
    window.addEventListener("online", on);
    window.addEventListener("offline", off);
    return () => {
      window.removeEventListener("online", on);
      window.removeEventListener("offline", off);
    };
  }, [setBrowserOnline]);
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
