import { useState, useRef, useEffect } from 'react';
import {
  Dialog, DialogContent, DialogTitle, DialogActions, Button,
  TextField, FormControl, FormLabel, Autocomplete, Box, Grid, Alert, 
  Backdrop
} from '@mui/material';
import { getPatientSearch, getDoctorSearch, bookAppointment, getAvailableSlots } from '../api/users/apiUser';
import dayjs from 'dayjs';
import axios from 'axios';
import CircularProgress from '@mui/material/CircularProgress';

const AppointmentBooking = ({ dialogopen, setDialogOpen }) => {
    const [formValues, setFormValues] = useState({
    date: '',           // e.g., '2025-08-04'
    time: '',           // e.g., '09:00'
    reason: '',
    patient_id: null,
    doctor_id: null,
    });


  const [formErrors, setFormErrors] = useState({});
  const [patientOptions, setPatientOptions] = useState([]);
  const [doctorOptions, setDoctorOptions] = useState([]);
  const [availableSlots, setAvailableSlots] = useState([]);
  const [patientInput, setPatientInput] = useState('');
  const [doctorInput, setDoctorInput] = useState('');
  const [successMessage, setSuccessMessage] = useState('');
  const [errorMessage, setErrorMessage] = useState('');
  const [alertMessage, setAlertMessage] = useState(false)
  const [loading, setLoading] = useState(false);
  const searchDebounce = useRef(null);

  const fetchAvailableSlots = async () => {
  if (!formValues.doctor_id || !formValues.date) return;
  try {
    const res = await getAvailableSlots({
      doctor_id: formValues.doctor_id,
      date: formValues.date,
    });
    setAvailableSlots(Array.isArray(res.data.slots) ? res.data.slots : []);
  } catch (err) {
    setErrorMessage("Error fetching slots", err);
    setAvailableSlots([]);
  }
};


  useEffect(() => {
  fetchAvailableSlots();
}, [formValues.doctor_id, formValues.date]);

  const handleSubmit = async (e) => {
    setLoading(true);
    e.preventDefault();
    const errors = validateForm();
    if (Object.keys(errors).length > 0) {
      setFormErrors(errors);
      return;
    }
    setFormErrors({});
    try {
        const combinedDatetime = dayjs(`${formValues.date}T${formValues.time}`).toISOString();

        const res = await bookAppointment({
        ...formValues,
        scheduled_at: combinedDatetime,
        });

      if (res.data.success) {
        setSuccessMessage(res.data.success);
        setErrorMessage('');
        setFormValues({
          scheduled_at: null,
          reason: '',
          time:'',
          patient_id: null,
          date:'',
          doctor_id: formValues.doctor_id,
        });
        setAlertMessage(true)
        setPatientInput('');
        setAvailableSlots([]);
      } else {
        setErrorMessage(res.data.error);
        setAlertMessage(true)
      }
    } catch (err) {
      setErrorMessage("Failed to book appointment");
      setAlertMessage(true)
    }finally{
      setLoading(false);
    }
  };

  const handleChange = (e) => {
    const { name, value } = e.target;
    setFormValues(prev => ({ ...prev, [name]: value }));
  };

  const handlePatientSearch = (_, value) => {
    if (value.length < 3) return;
    if (searchDebounce.current) clearTimeout(searchDebounce.current);
    searchDebounce.current = setTimeout(() => {
      getPatientSearch(value).then((res) => {
        setPatientOptions(res.data || []);
      });
    }, 400);
  };

  const handleDoctorSearch = (_, value) => {
    if (value.length < 3) return;
    if (searchDebounce.current) clearTimeout(searchDebounce.current);
    searchDebounce.current = setTimeout(() => {
      getDoctorSearch(value).then((res) => {
        setDoctorOptions(res.data || []);
      });
    }, 400);
  };

  const validateForm = () => {
    const errors = {};
    if (!formValues.reason || formValues.reason.trim() === '') {
      errors.reason = 'Reason is required';
    }
    if (!formValues.doctor_id) {
      errors.doctor_id = 'Doctor is required';
    }
    if (!formValues.patient_id) {
      errors.patient_id = 'Patient is required';
    }
    if (!formValues.time) {
      errors.scheduled_at = 'Time slot is required';
    }
    return errors;
  };

  return (
    <Dialog open={dialogopen} onClose={() => setDialogOpen(false)} maxWidth="md" fullWidth >
      <Box sx={{ position: "relative" }}> {/* relative wrapper */}
        {/* Loader Overlay */}
        <Backdrop
          sx={{
            position: "absolute",
            inset: 0,
            zIndex: (theme) => theme.zIndex.modal + 1, // higher than dialog content
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            backgroundColor: "rgba(0,0,0,0.4)", // dim background
          }}
          open={loading}
        >
          <CircularProgress color="inherit" />
        </Backdrop>
      <Box component="form" onSubmit={handleSubmit}>
        <DialogTitle>Book Appointment</DialogTitle>
        <DialogContent> 
              <Grid container spacing={3}>
              <Grid item size={{xs:12,md:6,sm:12,lg:6,xl:6}}>
              <FormControl fullWidth>
                <FormLabel>Search Doctor</FormLabel>
                <Autocomplete
                  freeSolo
                  options={doctorOptions}
                  inputValue={doctorInput}
                  onInputChange={(e, value) => {
                    setDoctorInput(value);
                    handleDoctorSearch(e, value);
                  }}
                  onChange={(e, value) =>
                    setFormValues(prev => ({ ...prev, doctor_id: value?.doctor_id || null }))
                  }
                  getOptionLabel={(option) =>
                    typeof option === 'string' ? option : `${option.doctor_name ?? ''} (${option.specialization ?? ''})`
                  }
                  renderInput={(params) => (
                    <TextField
                      {...params}
                      label="Doctor"
                      error={!!formErrors.doctor_id}
                      helperText={formErrors.doctor_id}
                    />
                  )}
                />
              </FormControl>
            </Grid>
            <Grid item size={{xs:12,md:6,sm:12,lg:6,xl:6}}>
              <FormControl fullWidth>
                <FormLabel>Date</FormLabel>
                    <TextField
                    type="date"
                    value={formValues.date}
                    onChange={(e) =>
                        setFormValues(prev => ({
                        ...prev,
                        date: e.target.value
                        }))
                    }
                    fullWidth
                    />

              </FormControl>
            </Grid>
            <Grid item size={{xs:12,md:6,sm:12,lg:6,xl:6}}>
              <FormLabel>Available Time Slots</FormLabel>
                <Autocomplete
                options={availableSlots}
                getOptionLabel={(option) => option}
                value = {formValues.time}
                onChange={(e, value) =>
                    setFormValues(prev => ({
                    ...prev,
                    time: value
                    }))
                }
                renderInput={(params) => (
                    <TextField 
                    {...params}
                    label="Select Time"
                    error={!!formErrors.time}
                    helperText={formErrors.time}
                    />
                )}
                />

            </Grid>

            <Grid item size={{xs:12,md:6,sm:12,lg:6,xl:6}}>
              <FormControl fullWidth>
                <FormLabel>Search Patient</FormLabel>
                <Autocomplete
                  freeSolo
                  options={patientOptions}
                  inputValue={patientInput}
                  onInputChange={(e, value) => {
                    setPatientInput(value);
                    handlePatientSearch(e, value);
                  }}
                  onChange={(e, value) =>
                    setFormValues(prev => ({ ...prev, patient_id: value?.id || null }))
                  }
                  getOptionLabel={(option) =>
                    typeof option === 'string' ? option : `${option.name ?? ''} (${option.phone ?? ''})`
                  }
                  renderInput={(params) => (
                    <TextField
                      {...params}
                      label="Patient"
                      error={!!formErrors.patient_id}
                      helperText={formErrors.patient_id}
                    />
                  )}
                />
              </FormControl>
            </Grid>

          

            <Grid item size={{xs:12}}>
              <FormLabel>Reason for Visit</FormLabel>
              <TextField
                name="reason"
                value={formValues.reason}
                onChange={handleChange}
                multiline
                rows={3}
                fullWidth
                error={!!formErrors.reason}
                helperText={formErrors.reason}
              />
            </Grid>
          </Grid> 
          {alertMessage && successMessage && <Alert
          severity="success" onClose={() => setAlertMessage(false)} >
            {successMessage}
          </Alert>}
          {alertMessage && errorMessage && <Alert
          severity="error" onClose={() => setAlertMessage(false)} >
            {errorMessage}
          </Alert>}
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setDialogOpen(false)}>Cancel</Button>
          <Button variant="contained" type="submit">Confirm</Button>
        </DialogActions>
      </Box>
      </Box>
    </Dialog>
  );
};

export default AppointmentBooking;
