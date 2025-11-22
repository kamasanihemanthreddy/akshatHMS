import { useState } from 'react'
import {
  chartsCustomizations,
  dataGridCustomizations,
  datePickersCustomizations,
  treeViewCustomizations,
} from './theme/customizations';
import { BrowserRouter, Routes, Route } from 'react-router-dom'

import CssBaseline from '@mui/material/CssBaseline';
import AppTheme from './shared-theme/AppTheme';
import DashboardLayout from './components/DashboardLayout'
import Login from './auth/Login'
import PrivateRoute from './auth/PrivateRoute';
import Dashboard from './components/Dashboard';
import { primaryListItems } from './components/MenuRoutes';
import Unauthorized from './errors/unAuthorised';
import NotFound from './errors/notFound';
import ServerError from './errors/ServerError';
const xThemeComponents = {
  ...chartsCustomizations,
  ...dataGridCustomizations,
  ...datePickersCustomizations,
  ...treeViewCustomizations,
};


const generateRoutes = (items) => {
  return items.flatMap((item) => {
    if (item.children) {
      return generateRoutes(item.children);
    }

    if (!item.element || item.path === '#') return [];

    return (
      <Route
        key={item.path}
        path={item.path}
        element={
          <PrivateRoute page={item.page} action={item.action}>
            {item.element}
          </PrivateRoute>
        }
      />
    );
  });
};




function App(props) {
  const [count, setCount] = useState(0)

  return (
      <AppTheme {...props}  themeComponents={xThemeComponents}>
          <CssBaseline enableColorScheme />
          <BrowserRouter>
            <Routes>
              <Route path="/" element={<Login />} />
              <Route element={<PrivateRoute><DashboardLayout /></PrivateRoute>}>
                {generateRoutes(primaryListItems)}
              </Route>
              <Route element={<PrivateRoute><DashboardLayout /></PrivateRoute>}>
                <Route path="/unauthorized" element={<Unauthorized />} />
              </Route>
              <Route element={<PrivateRoute><DashboardLayout /></PrivateRoute>}>
                <Route path="/*" element={<NotFound />} />
              </Route>
              <Route element={<PrivateRoute><DashboardLayout /></PrivateRoute>}>
                <Route path="/server-error" element={<ServerError />} />
              </Route>
            </Routes>
          </BrowserRouter>
    </AppTheme>
  )
}

export default App