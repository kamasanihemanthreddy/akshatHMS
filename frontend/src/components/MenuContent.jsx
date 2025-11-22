import  React, {useState} from 'react';
import List from '@mui/material/List';
import ListItem from '@mui/material/ListItem';
import ListItemButton from '@mui/material/ListItemButton';
import ListItemIcon from '@mui/material/ListItemIcon';
import ListItemText from '@mui/material/ListItemText';
import Stack from '@mui/material/Stack';
import Link from '@mui/material/Link';
import Button from '@mui/material/Button';
import ExpandLess from '@mui/icons-material/ExpandLess';
import ExpandMore from '@mui/icons-material/ExpandMore';
import Collapse from '@mui/material/Collapse';
import {primaryListItems,secondaryListItems} from './MenuRoutes'
import { Routes, Route,useNavigate,useLocation } from 'react-router-dom';
import {useAuth} from '../auth/authContext';

export default function MenuContent() {
const location = useLocation()
const navigate = useNavigate();
const {user, hasPermission } = useAuth()
const [open, setOpen] = React.useState(true);
const [openSubmenus, setOpenSubmenus] = useState({});

const handleMenuClick = (path) => {
  if (path.startsWith('?')) {
    navigate(`${location.pathname}${path}`);
  } else {
    console.log(path,"-----------")
    navigate(path);
  }
};

const handleClick = () => {
  setOpen(!open);
};

const handleToggleSubmenu = (text) => {
    setOpenSubmenus((prev) => ({
      ...prev,
      [text]: !prev[text],
      }));
  };
  
const isAccessible = (item) => hasPermission(item.page, item.action);


  return (
    <Stack sx={{ flexGrow: 1, p: 1, justifyContent: 'space-between' }}>
      <List dense>
      {primaryListItems.map((item, index) => {
        const childItems = item.children || [];
        const visibleChildren = childItems.filter(isAccessible);
        const showParent = isAccessible(item) || visibleChildren.length > 0;

        if (!showParent) return null;

        return (
          <React.Fragment key={index}>
            <ListItem disablePadding sx={{ display: "block" }}>
              <ListItemButton
                selected={location.pathname === item.path}
                onClick={() =>
                  childItems.length > 0
                    ? handleToggleSubmenu(item.text)
                    : handleMenuClick(item.path)
                }
              >
                <ListItemIcon>{item.icon}</ListItemIcon>
                <ListItemText primary={item.text} />
                {childItems.length > 0 ? (
                  openSubmenus[item.text] ? <ExpandLess /> : <ExpandMore />
                ) : null}
              </ListItemButton>
            </ListItem>

            {childItems.length > 0 && (
              <Collapse in={openSubmenus[item.text]} timeout="auto" unmountOnExit>
                <List component="div" disablePadding>
                  {visibleChildren.map((subItem, subIndex) => (
                    <ListItem key={subIndex} disablePadding sx={{ p: 0 }}>
                      <ListItemButton
                        selected={location.pathname === subItem.path}
                        onClick={() => handleMenuClick(subItem.path)}
                      >
                        <ListItemIcon>{subItem.icon}</ListItemIcon>
                        <ListItemText primary={subItem.text} />
                      </ListItemButton>
                    </ListItem>
                  ))}
                </List>
              </Collapse>
            )}
          </React.Fragment>
        );
      })}
    </List>
      <List dense>
        {secondaryListItems.map((item, index) => (
          <ListItem key={index} disablePadding sx={{ display: 'block' }}>
            <ListItemButton selected={location.pathname === item.path} onClick={() => handleMenuClick(item.path)}>
              <ListItemIcon>{item.icon}</ListItemIcon>
              <ListItemText primary={item.text} />
            </ListItemButton>
          </ListItem>
        ))}
      </List>
    </Stack>
  );
}