import React, { useEffect } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { dgGetToken, dgClearAuth, dgGetRoleFromToken, dgIsRoleAllowed } from "../lib/dgAuth";

export default function RequireRole({ allow, children }) {
  const nav = useNavigate();
  const loc = useLocation();

  const token = dgGetToken();
  const role = dgGetRoleFromToken(token);

  useEffect(() => {
    // No token: must login
    if (!token) {
      nav("/login", { replace: true });
      return;
    }

    // Wrong role: MUST log out to access other screens
    if (!dgIsRoleAllowed(role, allow)) {
      dgClearAuth();
      nav("/login?reason=role", { replace: true, state: { from: loc.pathname } });
      return;
    }
  }, [token, role, allow, nav, loc.pathname]);

  if (!token) return null;
  if (!dgIsRoleAllowed(role, allow)) return null;

  const doLogout = () => {
    dgClearAuth();
    nav("/login", { replace: true });
  };

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "flex-end", padding: "8px 10px" }}>
        <button onClick={doLogout}>Log out</button>
      </div>
      {children}
    </div>
  );
}