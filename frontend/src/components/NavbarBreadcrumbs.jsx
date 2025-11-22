import * as React from 'react';
import { styled } from '@mui/material/styles';
import Typography from '@mui/material/Typography';
import Breadcrumbs, { breadcrumbsClasses } from '@mui/material/Breadcrumbs';
import NavigateNextRoundedIcon from '@mui/icons-material/NavigateNextRounded';
import { useLocation, Link as RouterLink } from 'react-router-dom';

const StyledBreadcrumbs = styled(Breadcrumbs)(({ theme }) => ({
  margin: theme.spacing(1, 0),
  [`& .${breadcrumbsClasses.separator}`]: {
    color: (theme.vars || theme).palette.action.disabled,
    margin: 1,
  },
  [`& .${breadcrumbsClasses.ol}`]: {
    alignItems: 'center',
  },
}));

export default function NavbarBreadcrumbs() {
  const location = useLocation();
  const pathSegments = location.pathname.split('/').filter(Boolean);

  const breadcrumbs = pathSegments.map((segment, index) => {
    const path = '/' + pathSegments.slice(0, index + 1).join('/');
    const isLast = index === pathSegments.length - 1;
    const label = decodeURIComponent(segment.replace(/-/g, ' ')).replace(/\b\w/g, c => c.toUpperCase());

    return isLast ? (
      <Typography key={path} variant="body1" sx={{ color: 'text.primary', fontWeight: 600 }}>
        {label}
      </Typography>
    ) : (
       
      // <Typography
      //   key={path}
      //   component={RouterLink}
      //   to={path}
      //   variant="body1"
      //   sx={{ textDecoration: 'none', color: 'text.secondary' }}
      // >
      //   {label}
      // </Typography>
      <Typography
        key={path}
        variant="body1"
        sx={{ textDecoration: 'none', color: 'text.secondary' }}
      >
        {label}
      </Typography>

    );
  });

  return (
    <StyledBreadcrumbs
      aria-label="breadcrumb"
      separator={<NavigateNextRoundedIcon fontSize="small" />}
    >
      <Typography variant="body1">Hosptial Management System</Typography>
      {breadcrumbs}
    </StyledBreadcrumbs>
  );
}
