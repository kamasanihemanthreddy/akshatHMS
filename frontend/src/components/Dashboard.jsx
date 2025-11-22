import {useEffect,useState} from 'react';
import Box from '@mui/material/Box';
import Grid from '@mui/material/Grid';
import {Button,Container} from '@mui/material'
import Typography from '@mui/material/Typography';
import { dashboardData } from '../api/users/apiUser';
import  StatCard from '../components/StatCard'
import { DataGrid } from '@mui/x-data-grid';
import { useSearchParams } from 'react-router-dom';

import AppointmentsToday from '../appcomponents/Appointments';
export default function Dashboard(props) {
  const [searchParams, setSearchParams] = useSearchParams();
  
  
  const handleBookClick = () => {
    const newParams = new URLSearchParams(searchParams);
    searchParams.set("modal", "bookAppointment");
    setSearchParams(searchParams);
  };

  return (
    <Box sx={{ width: '100%' }}>
  {/* Header Section */}
  <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 2 }}>
    <Typography component="h2" variant="h6">
      Overview
    </Typography>
    <Button variant="contained" onClick={handleBookClick}>
      + Book Appointment
    </Button>
  </Box>

  <Box sx={{width:"100%"}}>
      <Grid container  spacing={2}>
        <Grid size={{sx:12, sm:12, md:6, lg:6, xl:6}}>
            <AppointmentsToday />
        </Grid>
      </Grid>
    </Box>
</Box>

  );
}