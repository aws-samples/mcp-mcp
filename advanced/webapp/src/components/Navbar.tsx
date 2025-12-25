import React from 'react';
import { useAuthenticator } from '@aws-amplify/ui-react';
import { NavLink } from 'react-router-dom';
import {
  AppBar,
  Box,
  Button,
  Divider,
  Drawer,
  IconButton,
  List,
  ListItem,
  ListItemIcon,
  ListItemText,
  Toolbar,
  Typography,
} from '@mui/material';
import MenuIcon from '@mui/icons-material/Menu';
import HomeIcon from '@mui/icons-material/Home';
import { useLocation } from 'react-router-dom';

// メニューのリンク用コンポーネント
const ListItemLink: React.FC<{
  icon?: React.ReactNode;
  primary: string;
  to: string;
}> = (props) => {
  const { icon, primary, to } = props;

  return (
    <NavLink
      to={to}
      style={({ isActive }) => ({
        textDecoration: isActive ? 'underline' : 'none',
      })}
    >
      <ListItem>
        {icon ? <ListItemIcon>{icon}</ListItemIcon> : null}
        <ListItemText primary={primary} />
      </ListItem>
    </NavLink>
  );
};

// メニューに表示される項目
export const MainNavItems: React.FC<{
  user: string | undefined;
  onSignOutClick: () => void;
}> = (props) => {
  const user = props.user;
  return (
    <List>
      <ListItemLink to="/" icon={<HomeIcon />} primary="Home" />
      <Divider />
      <ListItem>
        <ListItemText>{user}</ListItemText>
      </ListItem>
      <ListItem>
        <Button variant="outlined" onClick={props.onSignOutClick}>
          SignOut
        </Button>
      </ListItem>
    </List>
  );
};

export const Navibar: React.FC = () => {
  const location = useLocation();
  const { signOut, user } = useAuthenticator();
  const [open, setOpen] = React.useState(false);
  const [currentPath, setCurrentPath] = React.useState(location.pathname);

  const toggleDrawer = (newOpen: boolean) => () => {
    setOpen(newOpen);
  };

  React.useEffect(() => {
    const { pathname } = location;
    console.log(`Old path: ${currentPath} New path: ${pathname}`);
    setCurrentPath(pathname);
    setOpen(false);
  }, [location]);

  return (
    <Box sx={{ flexGrow: 1, mb: 5 }}>
      <AppBar position="fixed">
        <Toolbar>
          <IconButton
            size="large"
            edge="start"
            color="inherit"
            aria-label="menu"
            sx={{ mr: 2 }}
            onClick={toggleDrawer(true)}
          >
            <MenuIcon />
          </IconButton>
          <Typography variant="h6" component="div" sx={{ flexGrow: 1 }}>
            MCPMCPクライアント
          </Typography>
        </Toolbar>
      </AppBar>
      <Drawer anchor={'top'} open={open} onClose={toggleDrawer(false)}>
        <MainNavItems
          user={user!.signInDetails!.loginId}
          onSignOutClick={signOut}
        ></MainNavItems>
      </Drawer>
    </Box>
  );
};
