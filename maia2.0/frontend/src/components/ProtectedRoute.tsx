import { Navigate } from "react-router-dom";
import { useApp } from "../hooks/provider";

const ProtectedRoute = ({ element }: any) => {
  const { user } = useApp();

  return user?.workflows_enabled ? element : <Navigate to="/" />;
};

export default ProtectedRoute;
