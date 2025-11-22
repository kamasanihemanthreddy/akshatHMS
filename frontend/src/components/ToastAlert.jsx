import * as React from 'react';
import Box from '@mui/material/Box';
import Snackbar from '@mui/material/Snackbar';
import Alert from '@mui/material/Alert';

export const ToastAlert = ({
  p_vertical = 'top',
  p_horizontal = 'left',
  hideduration = 6000,
  msg,
  p_open = false,
  p_severity = 'info',
  onClose,
}) => {
  return (
    <Box sx={{ width: 500 }}>
      <Snackbar
        open={p_open}
        autoHideDuration={hideduration}
        onClose={onClose}
        anchorOrigin={{ vertical: p_vertical, horizontal: p_horizontal }}
      >
        <Alert
          onClose={onClose}
          severity={p_severity}
          variant="filled"
          sx={{ width: '100%' }}
        >
          {msg}
        </Alert>
      </Snackbar>
    </Box>
  );
};
