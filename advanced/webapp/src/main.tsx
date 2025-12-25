import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { Amplify } from 'aws-amplify';
import { Authenticator } from '@aws-amplify/ui-react';
import './index.css';
import App from './App.tsx';

const config = {
  Auth: {
    Cognito: {
      userPoolClientId: import.meta.env.VITE_APP_COGNITO_USER_POOL_CLIENT_ID!,
      userPoolId: import.meta.env.VITE_APP_COGNITO_USER_POOL_ID!,
      identityPoolId: import.meta.env.VITE_APP_COGNITO_IDENTITY_POOL_ID,
    },
  },
};
Amplify.configure(config);

const root = createRoot(document.getElementById('root')!);
root.render(
  <StrictMode>
    <Authenticator
      children={() => <App />}
      variation="modal"
      hideSignUp
    ></Authenticator>
  </StrictMode>
);
