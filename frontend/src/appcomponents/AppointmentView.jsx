import * as React from 'react';
import Button from '@mui/material/Button';
import Dialog from '@mui/material/Dialog';
import ListItemText from '@mui/material/ListItemText';
import ListItemButton from '@mui/material/ListItemButton';
import List from '@mui/material/List';
import Divider from '@mui/material/Divider';
import AppBar from '@mui/material/AppBar';
import Toolbar from '@mui/material/Toolbar';
import IconButton from '@mui/material/IconButton';
import Typography from '@mui/material/Typography';
import CloseIcon from '@mui/icons-material/Close';
import Slide from '@mui/material/Slide';
import { Box } from '@mui/material';
import PropTypes from 'prop-types';
import { useTheme } from '@mui/material/styles';
import Tabs, { tabsClasses } from '@mui/material/Tabs';
import Tab from '@mui/material/Tab';
import useMediaQuery from '@mui/material/useMediaQuery';
import {Table} from '@mui/material';

import AppointmentDetailsTab from './AppointmentDetailsTab'
import PatientDetailsTab from './PatientDetailsTab'
import MedicalReportsTab from './MedicalRecordsTab';
import PrescriptionDetailsTab from './PrescriptionDetailsTab'


const Transition = React.forwardRef(function Transition(props, ref) {
  return <Slide direction="up" ref={ref} {...props} />;
});

function TabPanel(props) {
  const { children, value, index, ...other } = props;

  return (
    <div
      role="tabpanel"
      hidden={value !== index}
      id={`full-width-tabpanel-${index}`}
      aria-labelledby={`full-width-tab-${index}`}
      {...other}
    >
      {value === index && (
        <Box sx={{ p: 3 }}>
          <Typography>{children}</Typography>
        </Box>
      )}
    </div>
  );
}

TabPanel.propTypes = {
  children: PropTypes.node,
  index: PropTypes.number.isRequired,
  value: PropTypes.number.isRequired,
};

function a11yProps(index) {
  return {
    id: `full-width-tab-${index}`,
    'aria-controls': `full-width-tabpanel-${index}`,
  };
}

export default function FullScreenDialog({row, open, handleClickOpen, handleClose}) {
  const theme = useTheme();
  const isMobile = useMediaQuery(theme.breakpoints.down('sm')); // sm = mobile

  const [value, setValue] = React.useState(0);

  const handleChange = (event, newValue) => {
    setValue(newValue);
  };
  return (
    <React.Fragment>
      <Dialog
        fullScreen
        open={open}
        onClose={handleClose}
        slots={{
          transition: Transition,
        }}
      >
        <AppBar sx={{
        boxShadow: 0,
        bgcolor: 'background.paper',        
        borderBottom: '1px solid',
        borderColor: 'divider',
        top: 'var(--template-frame-height, 0px)',
        position: 'relative' 
      }} >
          <Toolbar>
            <Typography sx={{ ml: 1, flex: 1, color:'black' }} variant="h6" component="div" >
              Appointment Details 
            </Typography>
            {/* <Button autoFocus color="variant" onClick={handleClose}>
              save
            </Button> */}
            <IconButton
              edge="start"
              color="inherit"
              onClick={handleClose}
              aria-label="close"
            >
              <CloseIcon />
            </IconButton>
          </Toolbar>
           
        </AppBar>
          <Box
              sx={{
                width: "100%",
                maxWidth: { xs: "100%", sm: '100%', md: '100%', xl: '100%', lg:"100%"},
                bgcolor: "background.paper"
              }}
            >
              <Tabs
                value={value}
                onChange={handleChange}
                variant="scrollable"
                allowScrollButtonsMobile
                scrollButtons
                sx={{
                  width: "100%",
                  [`& .${tabsClasses.scrollButtons}`]: {
                    "&.Mui-disabled": { opacity: 0.3 }
                  }
                }}
              >
                <Tab label="Appointment/Patient Details" sx={{ minWidth: 250, width: 200 }} {...a11yProps(0)} />
                {/* <Tab label="Patient Details" sx={{ minWidth: 250, width: 200 }} {...a11yProps()} /> */}
                <Tab label="Medial Reports" sx={{ minWidth: 250, width: 200 }} {...a11yProps(1)} />
                <Tab label="Lab Reports Details"sx={{ minWidth: 250, width: 200 }}  {...a11yProps(2)} />
                <Tab label="Preception Details" sx={{ minWidth: 250, width: 200 }} {...a11yProps(3)} />
                <Tab label="Billing Details" sx={{ minWidth: 250, width: 200 }} {...a11yProps(4)} />
              </Tabs>
                <TabPanel value={value} index={0} dir={theme.direction}>
                 <AppointmentDetailsTab row={row}/>
                </TabPanel>
                {/* <TabPanel value={value} index={1} dir={theme.direction}>
                  Patient Details
                </TabPanel> */}
                 <TabPanel value={value} index={1} dir={theme.direction}>
                  <MedicalReportsTab row={row} />
                </TabPanel>
                <TabPanel value={value} index={2} dir={theme.direction}>
                  Lab Reports
                </TabPanel>
                <TabPanel value={value} index={3} dir={theme.direction}>
                 Preception Details
                </TabPanel>
                <TabPanel value={value} index={4} dir={theme.direction}>
                 Billing Details
                </TabPanel>
            </Box>
      </Dialog>
    </React.Fragment>
  );
}
