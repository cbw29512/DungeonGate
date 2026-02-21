import React, { useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { dgGetToken, dgGetRoleFromToken, dgRoleHome } from "../lib/dgAuth";

export default function Index() {
  const nav = useNavigate();

  useEffect(() => {
    const token = dgGetToken();
    if (!token) {
      nav("/login", { replace: true });
      return;
    }
    const role = dgGetRoleFromToken(token);
    nav(dgRoleHome(role), { replace: true });
  }, [nav]);

  return null;
}