
import { Navigate } from "react-router-dom";
import { useAuth } from "../auth/authContext";
import CircularProgress from "@mui/material/CircularProgress";
import { useEffect } from "react";
import {Box} from '@mui/material'
import {ToastAlert} from '../components/ToastAlert';

const PrivateRoute = ({ children, page = null, action = null }) => {
  const { user, loading, hasPermission } = useAuth();

  useEffect(() => {
    // If user is not loaded, we can handle loading state here if needed  
    if (user && user.permissions?.length === 0 && user.roles?.length ===0 ){
      return (
        <ToastAlert
            msg={'Role and Permissions are not defined for the User'}
            p_open={true}
            p_vertical="top"
            p_horizontal="right"
            hideduration={6000}
            p_severity={'error'}
          />
      );
    }
    if ((!loading && user && user.permissions?.length === 0)) {
      return (<ToastAlert
            msg={'Something went wrong'}
            p_open={true}
            p_vertical="top"
            p_horizontal="right"
            hideduration={6000}
            p_severity={'error'}
          />);
    }}, []);

  if (loading) return  <div style={{ display: "flex", justifyContent: "center", paddingTop: "2rem" }}>
     <Box
      sx={{
        position: "fixed",   // use 'absolute' for container-level center, 'fixed' for full-page overlay
        top: 0,
        left: 0,
        width: "100vw",
        height: "100vh",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        background: "rgba(255,255,255,0.5)", // Optional: semi-transparent background
        zIndex: 9999                           // Optional: on top of everything else
      }}
    >
      <CircularProgress size={70} />
    </Box>
  </div>;
  if (!user ) return <Navigate to="/" />;
    
  if (page && action && !hasPermission(page, action)) {
    return <Navigate to="/unauthorized" />;
  }

  return children;
};

export default PrivateRoute;
