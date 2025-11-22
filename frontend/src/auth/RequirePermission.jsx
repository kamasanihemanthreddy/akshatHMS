import React from 'react';
import { useAuth } from '../auth/authContext';
import { Outlet } from 'react-router-dom';
import { Box, Typography } from '@mui/material';

const RequirePermission = ({ page, action = "view" }) => {
  const { user, loading } = useAuth();

  if (loading) {
    return (
      <Box p={4}>
        <Typography>Loading...</Typography>
      </Box>
    );
  }

  const hasPermission = user?.permissions?.some(
    (perm) => perm.page === page && perm.action === action
  );

  if (!hasPermission) {
    return (
      <Box p={4}>
        <Typography variant="h6" color="error">
          🚫 You are not authorized to access this section.
        </Typography>
      </Box>
    );
  }

  return <Outlet />;
};

export default RequirePermission;
