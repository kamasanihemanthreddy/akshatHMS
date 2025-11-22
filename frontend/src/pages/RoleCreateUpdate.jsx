// components/RoleForm.jsx
import React, { useState, useEffect } from 'react';
import { Box, TextField, Button } from '@mui/material';

const RoleForm = ({ onCancel, onSubmit, defaultData }) => {
  const [name, setName] = useState('');

  useEffect(() => {
    if (defaultData) {
      setName(defaultData.name || '');
    }
  }, [defaultData]);
   
  const handleSubmit = (e) => {
    e.preventDefault();
    const payload = { ...defaultData, name };
    onSubmit(payload);
  };

  return (
    <Box component="form" onSubmit={handleSubmit} sx={{ p: 2 }}>
      <TextField
        label="Role Name"
        variant="outlined"
        fullWidth
        required
        onKeyDown={(e) => {
          if (e.key === " ") {
            e.preventDefault();
          }
        }}
        value={name}
        onChange={(e) => setName(e.target.value.toLowerCase())}
        sx={{ mb: 2 }}
      />
      <Box display="flex" gap={2}>
        <Button type="submit" variant="contained">
          {defaultData ? 'Update Role' : 'Create Role'}
        </Button>
        <Button onClick={onCancel} variant="outlined">
          Cancel
        </Button>
      </Box>
    </Box>
  );
};

export default RoleForm;
