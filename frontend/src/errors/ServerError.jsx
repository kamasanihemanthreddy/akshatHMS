// ServerError.jsx
import React from 'react';
import { Box, Typography, Button } from '@mui/material';
import HighlightOffIcon from '@mui/icons-material/HighlightOff';
import { useNavigate } from 'react-router-dom';

const ServerError = () => {
  const navigate = useNavigate();

  return (
    <Box
      display="flex"
      flexDirection="column"
      alignItems="center"
      justifyContent="center"
      height="80vh"
      textAlign="center"
      px={2}
      width={{ xs: '100%', sm: '100%', md: '100%', lg:'100%'}}
    >
      <HighlightOffIcon sx={{ fontSize: 100, color: 'error.main', mb: 2 }} />
      <Typography variant="h3" gutterBottom>
        500 - Server Error
      </Typography>
      <Typography variant="body1" color="text.secondary" mb={4}>
        Something went wrong on our end. Please try again later.
      </Typography>
      <Button variant="contained" onClick={() => navigate('/')}>
        Go to Home
      </Button>
    </Box>
  );
};

export default ServerError;
