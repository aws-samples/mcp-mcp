import * as React from 'react';
import { Outlet } from 'react-router-dom';

import { createTheme, ThemeProvider } from '@mui/material/styles';

import { Navibar } from '../components/Navbar';
import { CssBaseline, Stack } from '@mui/material';

const mdTheme = createTheme({
  palette: {
    mode: 'light',
    primary: {
      main: '#04953eff',
    },
    background: {
      default: '#8B4513',
    },
  },
});

/* ページ全体のレイアウト */
const Dashboard: React.FC = () => {
  return (
    <ThemeProvider theme={mdTheme}>
      <CssBaseline />
      <Stack>
        <Navibar />
        <Outlet />
      </Stack>
    </ThemeProvider>
  );
};

export default Dashboard;
