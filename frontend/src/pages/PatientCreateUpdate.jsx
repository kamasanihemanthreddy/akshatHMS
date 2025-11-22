import React, { useEffect } from 'react';
import {
  Box, Grid, TextField, Button, FormControl, InputLabel,
  Select, MenuItem, FormHelperText, Card, CardActionArea, CardContent, CardHeader, 
  CardActions,
  Divider
} from '@mui/material';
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

const PatientForm = ({ onCancel, onSubmit, defaultData }) => {
  const {
    handleSubmit,
    control,
    reset,
    formState: { errors }
  } = useForm({
    defaultValues: {
      name: '',
      phone: '',
      emergency_contact: '',
      address: '',
      gender: '',
      blood_group: ''
    },
    resolver: yupResolver(schema)
  });

  // Fill form with defaultData (for edit mode)
  useEffect(() => {
    if (defaultData) {
      reset(defaultData);
    }
  }, [defaultData, reset]);

  const onFormSubmit = (data) => {
    onSubmit({ ...defaultData, ...data });
  };

  return (
    <Box component="form" onSubmit={handleSubmit(onFormSubmit)} sx={{ width: '100%', maxWidth: '100%' }}>
      <Card>
        <CardHeader 
        title={defaultData ? 'Update Patient Information ' : 'Create Patient Information'}
        subheader="Fill the patient details which are all required">
        </CardHeader>
        <Divider />
        <CardContent sx={{m:2}}>
            <Grid container spacing={2}>

        <Grid item  size={{ xs:12 , md:6, lg:4 }}>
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

        <Grid item size={{ xs:12 , md:6, lg:4 }}>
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

        <Grid item size={{ xs:12 , md:6, lg:4 }}>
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

        <Grid item size={{ xs:12 , md:6, lg:4 }}>
          <Controller
            name="gender"
            control={control}
            render={({ field }) => (
              <FormControl fullWidth error={!!errors.gender}>
                <InputLabel id="gender-label">Gender</InputLabel>
                <Select
                  {...field}
                  labelId="gender-label"
                  id="gender"
                  label="Gender"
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

        <Grid item size={{ xs:12 , md:6, lg:4 }}>
          <Controller
            name="blood_group"
            control={control}
            render={({ field }) => (
              <FormControl fullWidth>
                <InputLabel id="blood-group-label">Blood Group</InputLabel>
                <Select
                  {...field}
                  labelId="blood-group-label"
                  id="blood_group"
                  label="Blood Group"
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

        <Grid item size={{ xs:12 , md:6, lg:4 }}>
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
              {defaultData ? 'Update Patient' : 'Create Patient'}
            </Button>
            <Button onClick={onCancel} variant="outlined">
              Cancel
            </Button>
          </Box>
        </CardActions>
      </Card>
      

      
    </Box>
  );
};

export default PatientForm;
