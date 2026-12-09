import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import { useAuth } from "./auth";
import { Loading } from "./components/Common";
import AppShell from "./components/Layout";
import { AuthPage } from "./pages/Auth";
import { BuyerHome, NewDemand } from "./pages/Buyer";
import { EditHarvest, FarmerHome, HarvestDetail, NewHarvest } from "./pages/Farmer";
import Landing from "./pages/Landing";
import Enquiries from "./pages/Enquiries";
import Marketplace, { ListingDetail } from "./pages/Marketplace";
import Nearby from "./pages/Nearby";
import Offers from "./pages/Offers";
import { PrivacyPage, TermsPage } from "./pages/Legal";
import { ForgotPage, ResetPage } from "./pages/Recover";
import Settings from "./pages/Settings";
import PublicShell from "./components/PublicShell";
import CourierHome from "./pages/Courier";
import { MyProfile, PublicProfile } from "./pages/Profile";

function Home() {
  const { user } = useAuth();
  if (user.role === "courier") return <CourierHome />;
  return user.role === "farmer" ? <FarmerHome /> : <BuyerHome />;
}

function Private({ children }) {
  const { user, ready } = useAuth();
  if (!ready) return <Loading text="Opening FarmLink" />;
  return user ? children : <Navigate to="/login" replace />;
}

function FarmerOnly({ children }) {
  const { user } = useAuth();
  return user.role === "farmer" ? children : <Navigate to="/app" replace />;
}
function NotCourier({ children }) {
  const { user } = useAuth();
  return user.role === "courier" ? <Navigate to="/app" replace /> : children;
}
function BuyerOnly({ children }) {
  const { user } = useAuth();
  return user.role === "buyer" ? children : <Navigate to="/app" replace />;
}

// Signed-in people go straight to their app instead of seeing the landing page again.
function Public({ children }) {
  const { user, ready } = useAuth();
  if (!ready) return <Loading text="Opening FarmLink" />;
  return user ? <Navigate to="/app" replace /> : children;
}

// The public marketplace: visitors see it as is, signed-in people get the full version.
function OpenToAll({ children }) {
  const { user, ready } = useAuth();
  const { pathname } = useLocation();
  if (!ready) return <Loading text="Opening FarmLink" />;
  return user ? <Navigate to={`/app${pathname}`} replace /> : children;
}

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Public><Landing /></Public>} />
      <Route path="/marketplace" element={<OpenToAll><PublicShell><Marketplace publicMode /></PublicShell></OpenToAll>} />
      <Route path="/marketplace/:id" element={<OpenToAll><PublicShell><ListingDetail publicMode /></PublicShell></OpenToAll>} />
      <Route path="/login" element={<Public><AuthPage mode="login" /></Public>} />
      <Route path="/terms" element={<PublicShell><TermsPage /></PublicShell>} />
      <Route path="/privacy" element={<PublicShell><PrivacyPage /></PublicShell>} />
      <Route path="/forgot" element={<Public><ForgotPage /></Public>} />
      <Route path="/reset" element={<Public><ResetPage /></Public>} />
      <Route path="/register" element={<Public><AuthPage mode="register" /></Public>} />
      <Route path="/app" element={<Private><AppShell /></Private>}>
        <Route index element={<Home />} />
        <Route path="harvests/new" element={<FarmerOnly><NewHarvest /></FarmerOnly>} />
        <Route path="harvests/:id/edit" element={<FarmerOnly><EditHarvest /></FarmerOnly>} />
        <Route path="harvests/:id" element={<FarmerOnly><HarvestDetail /></FarmerOnly>} />
        <Route path="demands/new" element={<BuyerOnly><NewDemand /></BuyerOnly>} />
        <Route path="nearby" element={<BuyerOnly><Nearby /></BuyerOnly>} />
        <Route path="marketplace" element={<NotCourier><Marketplace /></NotCourier>} />
        <Route path="marketplace/:id" element={<NotCourier><ListingDetail /></NotCourier>} />
        <Route path="enquiries" element={<NotCourier><Enquiries /></NotCourier>} />
        <Route path="offers" element={<NotCourier><Offers /></NotCourier>} />
        <Route path="settings" element={<Settings />} />
        <Route path="profile" element={<MyProfile />} />
        <Route path="people/:id" element={<PublicProfile />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
