import React, { useState } from 'react';
import {
  Box, Grid, TextField, Button, FormControl, InputLabel,
  Select, MenuItem, FormHelperText, Card, CardContent, CardHeader, 
  CardActions, Divider, Dialog, Alert
} from '@mui/material';
import { createPatient } from '../api/users/apiUser';
import { useForm, Controller } from 'react-hook-form';
import { yupResolver } from '@hookform/resolvers/yup';
import * as yup from 'yup';

const blood_groups = {
  'A+': 'A Positive',
  'A-': 'A Negative',
  'B+': 'B Positive',
  'B-': 'B Negative',
  'AB+': 'AB Positive',
  'AB-': 'AB Negative',
  'O-': 'O Negative',
  'O+': 'O Positive',
};

const schema = yup.object().shape({
  name: yup.string().required('Name is required'),
  phone: yup.string().required('Phone number is required'),
  gender: yup.string().required('Select the gender from dropdown'),
  address: yup.string().required('Address is required'),
  blood_group: yup.string().nullable(),
  emergency_contact: yup.string().nullable()
});

function CreatePatient({ dialogopen, setDialogOpen }) {
    const [successMessage,setSuccessMessage] = useState('')
    const [errorMessage ,setErrorMessage] = useState('')
    const [alertMessage, setAlertMessage] = useState(false)
  const { control, handleSubmit, formState: { errors }, reset } = useForm({
    resolver: yupResolver(schema),
    defaultValues: {
      name: '',
      phone: '',
      emergency_contact: '',
      gender: '',
      blood_group: '',
      address: ''
    }
  });

  const onSubmit = async (data) => {
    try {
        const response = await createPatient(data);
        if (response.data.success) {
            setSuccessMessage('Patient Created Successfully');
            setErrorMessage(null);
        } else {
            setErrorMessage(response.data.error);
            setSuccessMessage(null);
        }
        setAlertMessage(true);
        fetchData(); // refresh table
    } catch (error) {
        console.log(error.response)
        setErrorMessage(error.response?.data?.error || 'Failed to create patient');
        setSuccessMessage(null);
        setAlertMessage(true);
    }
    reset();
    //setDialogOpen(false)
  };

  const onCancel = () => {
    reset(); // clears form when closing
    setDialogOpen(false);
  };

  return (
    <Dialog open={dialogopen} onClose={onCancel} maxWidth="md" fullWidth>
      <Box component="form" onSubmit={handleSubmit(onSubmit)} sx={{ width: '100%' }}>
        <Card>
          <CardHeader 
            title="Create Patient Information"
            subheader="Fill the patient details which are all required"
          />
          <Divider />
          <CardContent sx={{ m: 2 }}>
            <Grid container spacing={2}>
              {/* Name */}
              <Grid item size={{xs:12, md:6, lg:6, xl:4}}>
                <Controller
                  name="name"
                  control={control}
                  render={({ field }) => (
                    <TextField
                      {...field}
                      label="Name"
                      fullWidth
                      error={!!errors.name}
                      helperText={errors.name?.message}
                    />
                  )}
                />
              </Grid>

              {/* Phone */}
              <Grid item size={{xs:12, md:6, lg:6, xl:4}}>
                <Controller
                  name="phone"
                  control={control}
                  render={({ field }) => (
                    <TextField
                      {...field}
                      label="Mobile Number"
                      fullWidth
                      error={!!errors.phone}
                      helperText={errors.phone?.message}
                    />
                  )}
                />
              </Grid>

              {/* Emergency Contact */}
              <Grid item size={{xs:12, md:6, lg:6, xl:4}}>
                <Controller
                  name="emergency_contact"
                  control={control}
                  render={({ field }) => (
                    <TextField
                      {...field}
                      label="Emergency Contact"
                      fullWidth
                    />
                  )}
                />
              </Grid>

              {/* Gender */}
              <Grid item size={{xs:12, md:6, lg:6, xl:4}}>
                <Controller
                  name="gender"
                  control={control}
                  render={({ field }) => (
                    <FormControl fullWidth error={!!errors.gender}>
                      <InputLabel id="gender-label">Gender</InputLabel>
                      <Select
                        {...field}
                        labelId="gender-label"
                      >
                        <MenuItem value=""><em>-- Select Gender --</em></MenuItem>
                        <MenuItem value="male">Male</MenuItem>
                        <MenuItem value="female">Female</MenuItem>
                        <MenuItem value="other">Other</MenuItem>
                      </Select>
                      <FormHelperText>{errors.gender?.message}</FormHelperText>
                    </FormControl>
                  )}
                />
              </Grid>

              {/* Blood Group */}
              <Grid item size={{xs:12, md:6, lg:6, xl:4}}>
                <Controller
                  name="blood_group"
                  control={control}
                  render={({ field }) => (
                    <FormControl fullWidth>
                      <InputLabel id="blood-group-label">Blood Group</InputLabel>
                      <Select
                        {...field}
                        labelId="blood-group-label"
                      >
                        <MenuItem value=""><em>-- Select Blood Group --</em></MenuItem>
                        {Object.entries(blood_groups).map(([key, value]) => (
                          <MenuItem key={key} value={key}>{value}</MenuItem>
                        ))}
                      </Select>
                    </FormControl>
                  )}
                />
              </Grid>

              {/* Address */}
              <Grid item size={{xs:12, md:6, lg:6, xl:4}}>
                <Controller
                  name="address"
                  control={control}
                  render={({ field }) => (
                    <TextField
                      {...field}
                      label="Address"
                      fullWidth
                      multiline
                      rows={4}
                      error={!!errors.address}
                      helperText={errors.address?.message}
                    />
                  )}
                />
              </Grid>
            </Grid>
          </CardContent>
          <CardActions>
            <Box gap={2} mt={2} sx={{ display: 'flex' }}>
              <Button type="submit" variant="contained">
                Create Patient
              </Button>
              <Button onClick={onCancel} variant="outlined">
                Cancel
              </Button>
            </Box>
            
          </CardActions>
          {alertMessage && successMessage && <Alert
            severity="success" onClose={() => setAlertMessage(false)} >
            {successMessage}
            </Alert>}
            {alertMessage && errorMessage && <Alert
            severity="error" onClose={() => setAlertMessage(false)} >
            {errorMessage}
            </Alert>}
        </Card>
      </Box>
    </Dialog>
  );
}

export default CreatePatient;
