import HomeRoundedIcon from '@mui/icons-material/HomeRounded';
import AnalyticsRoundedIcon from '@mui/icons-material/AnalyticsRounded';
import PeopleRoundedIcon from '@mui/icons-material/PeopleRounded';
import AssignmentRoundedIcon from '@mui/icons-material/AssignmentRounded';
import SettingsRoundedIcon from '@mui/icons-material/SettingsRounded';
import InfoRoundedIcon from '@mui/icons-material/InfoRounded';
import HelpRoundedIcon from '@mui/icons-material/HelpRounded';
import Dashboard from './Dashboard';
import Role from '../pages/Role';
import PatientDetails from '../pages/Patients';
import Appointments from '../appcomponents/Appointments'
import Permissions from '../pages/Premissions'
import RolePermissions from '../pages/RolePermissions';
import UserRole from '../pages/UserRole'
export const secondaryListItems = [
    {
      text: 'Book Appointment',
      icon: <AssignmentRoundedIcon />,
      path: '?modal=bookAppointment',
      action: 'create',
      page: 'appointment'
    },
    { text: 'About', 
      icon: <InfoRoundedIcon />, 
      element:<></>, 
      path:'#'
    },
    { text: 'Feedback', 
      icon: <HelpRoundedIcon />,
      element:<></>, 
      path:'#',
      roles:['admin','patient','doctor','nurse','receptionist','pharamacy'] },
  ];

export const primaryListItems = [
      { text: 'Dashoard',
      icon: <HomeRoundedIcon />,
      element:<Dashboard /> ,
      path:'/dashboard',
      action: 'view',
      page: 'dashboard',
    },
    {
      text:"Appointments",
      icon:<HelpRoundedIcon />,
      path:'#',
      action:'view',
      page:'appointment',
      children:[{
        text: 'Todays Appointment', 
        icon: <PeopleRoundedIcon /> , 
        element:<Appointments booking_type='today' />,
        path:'/appointment/today',
        action: 'view',
        page: 'appointment'
      },{
        text: 'Appointments', 
        icon: <PeopleRoundedIcon /> , 
        element:<Appointments booking_type='all' />,
        path:'/appointment/list',
        action: 'view',
        page: 'appointment'
      }]
    },
    
    { 
      text: 'Users', 
      icon: <PeopleRoundedIcon /> , 
      path:'#',
      action: 'view',
      page: 'users',
      children:[{text: 'Patients', 
                icon: <PeopleRoundedIcon /> , 
                element:<PatientDetails />,
                path:'/patient',
                action: 'view',
                page: 'patient'},
                {text: 'Staff', 
                icon: <PeopleRoundedIcon /> , 
                element:<></>,
                path:'/staff',
                action: 'view',
                page: 'staff'},
                {text: 'Doctors', 
                icon: <PeopleRoundedIcon /> , 
                element:<></>,
                path:'/doctors',
                action: 'view',
                page: 'doctors'},
                
                ]},
      {
        text:"Admin Operations",
        icon:<PeopleRoundedIcon />,
        path:"#",
        action:"view",
        page:"admin",
        children:[
          { text: 'Roles',
            icon: <HomeRoundedIcon />,
            element:<Role /> ,
            path:'/roles',
            action: 'view',
            page: 'role'
          },
          {
            text:"Permissions",
            icon:<HomeRoundedIcon />,
            element:<Permissions />,  
            path:'/permissions',
            action:"view",
            page:"permission"
          },
          {
            text:"Role Permission",
            icon:<HomeRoundedIcon />,
            element:<RolePermissions />,
            path:"/role/permission",
            action:"view",
            page:'role_permission'
          },
          {
            text:"User Role Permission",
            icon:<HomeRoundedIcon />,
            element:<UserRole />,
            path:'/user/role/permission',
            action:"view",
            page:"userrole_permission"
          }
        ]
      }
  ]

  
