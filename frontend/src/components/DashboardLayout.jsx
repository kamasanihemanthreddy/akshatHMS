import {useState,useEffect} from 'react';

import { alpha } from '@mui/material/styles';
import CssBaseline from '@mui/material/CssBaseline';
import Box from '@mui/material/Box';
import Stack from '@mui/material/Stack';
import AppNavbar from './AppNavbar';
import Header from './Header';
import { Outlet } from 'react-router-dom';
import Grid from '@mui/material/Grid'
import { useSearchParams } from 'react-router-dom';
import AppointmentBooking from './AppointmentBooking';
import CreatePatient from '../appcomponents/CreatePatient';
import SpeedDial from '@mui/material/SpeedDial';
import SpeedDialIcon from '@mui/material/SpeedDialIcon';
import SpeedDialAction from '@mui/material/SpeedDialAction';
import LocalHospitalIcon from '@mui/icons-material/LocalHospital';
import SaveIcon from '@mui/icons-material/Save';
import PrintIcon from '@mui/icons-material/Print';
import ShareIcon from '@mui/icons-material/Share';
// import MainGrid from './components/pages/MainGrid';
import SideMenu from './SideMenu';


import AppTheme from '../shared-theme/AppTheme';
import {
  chartsCustomizations,
  dataGridCustomizations,
  datePickersCustomizations,
  treeViewCustomizations,
} from '../theme/customizations';

const xThemeComponents = {
  ...chartsCustomizations,
  ...dataGridCustomizations,
  ...datePickersCustomizations,
  ...treeViewCustomizations,
};

const actions = [
  { icon: <LocalHospitalIcon />, name: 'Book Appointment',modal: 'bookAppointment' },
  { icon: <SaveIcon />, name: 'Create Patient', modal: 'createPatient' },

];

const DashboardLayout = () => {
  const [searchParams, setSearchParams] = useSearchParams();
  const modalType = searchParams.get("modal");
  const [dialogopen, setDialogOpen] = useState(false);
  const [patientDialogOpen, setPatientDialogOpen] = useState(false)
  useEffect(() => {
  if (modalType === "bookAppointment") {
    setDialogOpen(true);
  }
  if (modalType === 'createPatient'){
    setPatientDialogOpen(true)
  }
}, [modalType]);

const closeModal = () => {
  setDialogOpen(false);
  setPatientDialogOpen(false);
  searchParams.delete("modal");
  setSearchParams(searchParams);
};
  return (

    <AppTheme themeComponents={xThemeComponents}>
    <CssBaseline enableColorScheme />
    <Box sx={{ display: 'flex' }}>
      <AppNavbar />
      <SideMenu />
      {/* Main content */}
      <Box
        component="main"
        sx={(theme) => ({
          flexGrow: 1,
          backgroundColor: theme.vars
            ? `rgba(${theme.vars.palette.background.defaultChannel} / 1)`
            : alpha(theme.palette.background.default, 1),
          overflow: 'auto',
        })}
      >
        <Stack
          spacing={2}
          sx={{
            alignItems: 'center',
            mx: 3,
            pb: 5,
            mt: { xs: 8, md: 0 },
          }}
        >
          <Header />
          <Box  sx={{ width: '100%', maxWidth: { sm: '100%', md: '1700px' } }}>
         
        <Grid
              container
              spacing={2}
              columns={12}
              sx={{ mb: (theme) => theme.spacing(2) }}
            >
              <Outlet />
            </Grid>

            {/* SpeedDial Floating Button */}
            <Box
              sx={{
                position: 'fixed',
                bottom: 10,
                right: 10,
                zIndex: 1300, // Keep it above drawers/sidebars
              }}
            >
              <SpeedDial
                ariaLabel="SpeedDial for quick actions"
                icon={<SpeedDialIcon />}
              >
                {actions.map((action) => (
                  <SpeedDialAction
                    key={action.name}
                    icon={action.icon}
                    tooltipTitle={action.name}
                    onClick={() => {
                      setSearchParams({ modal: action.modal });
                    }}
                  />
                ))}
              </SpeedDial>

            </Box>

            <AppointmentBooking dialogopen={dialogopen} setDialogOpen={closeModal} />
            <CreatePatient dialogopen={patientDialogOpen} setDialogOpen={closeModal} />

          </Box>
        </Stack>
            
      </Box>
    </Box>
  </AppTheme>
   
  );
};

export default DashboardLayout;
