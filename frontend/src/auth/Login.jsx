import * as React from 'react';
import Box from '@mui/material/Box';
import Button from '@mui/material/Button';
import Checkbox from '@mui/material/Checkbox';
import CssBaseline from '@mui/material/CssBaseline';
import FormControlLabel from '@mui/material/FormControlLabel';
import Divider from '@mui/material/Divider';
import FormLabel from '@mui/material/FormLabel';
import FormControl from '@mui/material/FormControl';
import Link from '@mui/material/Link';
import TextField from '@mui/material/TextField';
import Typography from '@mui/material/Typography';
import Stack from '@mui/material/Stack';
import MuiCard from '@mui/material/Card';
import { styled } from '@mui/material/styles';
import AppTheme from '../shared-theme/AppTheme';
import ColorModeSelect from '../shared-theme/ColorModeSelect';
import { useState } from 'react';
import { Navigate, useNavigate } from 'react-router-dom';
import {useAuth} from '../auth/authContext'
import {ToastAlert} from '../components/ToastAlert';
import {loginUser} from '../api/users/apiUser';
import CircularProgress from '@mui/material/CircularProgress';
import { primaryListItems, secondaryListItems } from '../components/MenuRoutes';
import { useToast } from '../auth/ToastContext';



const Card = styled(MuiCard)(({ theme }) => ({
  display: 'flex',
  flexDirection: 'column',
  alignSelf: 'center',
  width: '100%',
  padding: theme.spacing(4),
  gap: theme.spacing(2),
  margin: 'auto',
  [theme.breakpoints.up('sm')]: {
    maxWidth: '450px',
  },
  boxShadow:
    'hsla(220, 30%, 5%, 0.05) 0px 5px 15px 0px, hsla(220, 25%, 10%, 0.05) 0px 15px 35px -5px',
  ...theme.applyStyles('dark', {
    boxShadow:
      'hsla(220, 30%, 5%, 0.5) 0px 5px 15px 0px, hsla(220, 25%, 10%, 0.08) 0px 15px 35px -5px',
  }),
}));

const SignInContainer = styled(Stack)(({ theme }) => ({
  minHeight: '100%',
  padding: theme.spacing(2),
  [theme.breakpoints.up('sm')]: {
    padding: theme.spacing(4),
  },
  '&::before': {
    content: '""',
    display: 'block',
    position: 'absolute',
    zIndex: -1,
    inset: 0,
    backgroundImage:
      'radial-gradient(ellipse at 50% 50%, hsl(210, 100%, 97%), hsl(0, 0%, 100%))',
    backgroundRepeat: 'no-repeat',
    ...theme.applyStyles('dark', {
      backgroundImage:
        'radial-gradient(at 50% 50%, hsla(210, 100%, 16%, 0.5), hsl(220, 30%, 5%))',
    }),
  },
}));

export default function SignIn(props) {
    const [username, setUsername] = useState('');
    const [password, setPassword] = useState('');
    const [usernameError, setusernameError] = React.useState(false);
    const [usernameErrorMessage, setusernameErrorMessage] = React.useState('');
    const [passwordError, setPasswordError] = React.useState(false);
    const [passwordErrorMessage, setPasswordErrorMessage] = React.useState('');
    const [error, setError] = useState('');
    const {showToast} = useToast();
    const { login, loading,user } = useAuth();
    const navigate = useNavigate();

    React.useEffect(() => {
      if (loading) return; // wait for user to load

      if (user) {
        if (user.permissions?.length > 0) {
          const redirectPath = findRedirectPath(user.permissions) || '/dashboard';
          navigate(redirectPath, { replace: true });
        } else {
          showToast("You do not have permission to access any pages. Please contact the administrator.", "error");
        }
      }else{
        showToast("You do not have permission to access any pages. Please contact the administrator.", "error");
      }
    }, [user, loading, navigate]);



    const findPathByPage = (routes, targetPage) => {
        for (const route of routes) {
          if (route.page === targetPage && route.path && route.path !== '#') {
            return route.path;
          }
          if (route.children) {
            const childPath = findPathByPage(route.children, targetPage);
            if (childPath) return childPath;
          }
        }
        return null;
      };

      const findRedirectPath = (permissions) => {
        const allRoutes = [...primaryListItems, ...secondaryListItems];
        for (const perm of permissions) {
          if(perm.action === 'view'){
             const path = findPathByPage(allRoutes, perm.page);
            if (path) return path;
          }
         
        }
        return null;
    };

   const handleSubmit = async (e) => {
      e.preventDefault();
      setError('');
      // if (!validateInputs()) return;
      try {
        const response = await loginUser(JSON.stringify({ username, password }));
        if (!response.data.error) {
          login(response.data.access_token, response.data.refresh_token); // This updates user state (async)
        } else {
          showToast(response.data.error,'error');
        }
      } catch (err) {
        showToast(err?.response?.data?.error || err.message || "Login failed",'error');
      }

      setUsername('');
      setPassword('');
    };


  const validateInputs = () => {
  let isValid = true;

  if (!username || username.trim().length < 3) {
    setusernameError(true);
    setusernameErrorMessage('Please enter a valid username.');
    isValid = false;
  } else {
    setusernameError(false);
    setusernameErrorMessage('');
  }

  if (!password || password.length < 6) {
    setPasswordError(true);
    setPasswordErrorMessage('Password must be at least 6 characters long.');
    isValid = false;
  } else {
    setPasswordError(false);
    setPasswordErrorMessage('');
  }

  return isValid;
};



  return (
    <AppTheme {...props}>
      <CssBaseline enableColorScheme />
      <SignInContainer direction="column" justifyContent="space-between">
        <ColorModeSelect sx={{ position: 'fixed', top: '1rem', right: '1rem' }} />
        <Card variant="outlined">
          <Typography
            component="h1"
            variant="h4"
            sx={{ width: '100%', fontSize: 'clamp(2rem, 10vw, 2.15rem)' }}
          >
            Sign in
          </Typography>
          <Box
            component="form"
            onSubmit={handleSubmit}
            noValidate
            sx={{
              display: 'flex',
              flexDirection: 'column',
              width: '100%',
              gap: 2,
            }}
          >
            <FormControl>
              <FormLabel htmlFor="email">Username</FormLabel>
              <TextField
                error={usernameError}
                value={username} 
                helperText={usernameErrorMessage}
                id="username"
                type="text"
                name="username"
                placeholder="username"
                autoFocus
                required
                fullWidth
                variant="outlined"
                onChange={(e) => setUsername(e.target.value)}
                color={usernameError ? 'error' : 'primary'}
              />
            </FormControl>
            <FormControl>
              <FormLabel htmlFor="password">Password</FormLabel>
              <TextField
               value={password} 
                error={passwordError}
                helperText={passwordErrorMessage}
                name="password"
                placeholder="••••••"
                type="password"
                id="password"
                autoComplete="current-password"
                autoFocus
                required
                fullWidth
                variant="outlined"
                onChange={(e) => setPassword(e.target.value)}
                color={passwordError ? 'error' : 'primary'}
              />
            </FormControl>
            <FormControlLabel
              control={<Checkbox value="remember" color="primary" />}
              label="Remember me"
            />
            <Button
              type="submit"
              fullWidth
              variant="contained"
            >
              Sign in
            </Button>
            
            
            <Link
              component="button"
              type="button"
              variant="body2"
              sx={{ alignSelf: 'center' }}
            >
              Forgot your password?
            </Link>
          </Box>
          
          <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
            
            <Typography sx={{ textAlign: 'center' }}>
              Don&apos;t have an account?{' '}
              <Link
                href="#"
                variant="body2"
                sx={{ alignSelf: 'center' }}
              >
                Sign up
              </Link>
            </Typography>
          </Box>
        </Card>
      </SignInContainer>
    </AppTheme>
  );
}
