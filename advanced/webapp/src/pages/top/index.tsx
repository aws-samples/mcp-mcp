import React, { useState, type ChangeEvent } from 'react';
import { fetchAuthSession } from 'aws-amplify/auth';
import {
  Box,
  TextField,
  Button,
  Paper,
  List,
  ListItem,
  Stack,
  CircularProgress,
} from '@mui/material';
import {
  Person as PersonIcon,
  Engineering as EngineeringIcon,
} from '@mui/icons-material';
import {
  BedrockAgentCoreClient,
  InvokeAgentRuntimeCommand,
} from '@aws-sdk/client-bedrock-agentcore';
import Markdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import remarkBreaks from 'remark-breaks';

interface ChatMessage {
  id: string;
  text: string;
  sender: 'user' | 'ai';
  timestamp: Date;
}

const Top: React.FC = () => {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [chatText, setChatText] = useState('');
  const [loading, setLoading] = useState(false);

  const addMessage = (text: string, sender: 'user' | 'ai') => {
    let cleanText =
      text.startsWith('"') && text.endsWith('"') ? text.slice(1, -1) : text;
    // エスケープシーケンスを実際の文字に変換
    cleanText = cleanText.replace(/\\n/g, '\n').replace(/\\t/g, '\t');
    const message: ChatMessage = {
      id: Date.now().toString(),
      text: cleanText,
      sender,
      timestamp: new Date(),
    };
    setMessages((prev) => [message, ...prev]);
  };

  const handleTextChange = (event: ChangeEvent<HTMLInputElement>) => {
    setChatText((event.target as HTMLInputElement).value);
  };

  const handleSend = async () => {
    if (!chatText.trim()) return;

    const session = await fetchAuthSession();
    const agentcoreClient = new BedrockAgentCoreClient({
      region: import.meta.env.VITE_APP_AWS_REGION,
      credentials: session.credentials,
    });

    addMessage(chatText, 'user');
    setLoading(true);

    const jsonPayload = { prompt: chatText };
    const input = {
      agentRuntimeArn: import.meta.env.VITE_AGENTCORE_ENDPOINT_ARN,
      qualifier: 'DEFAULT',
      payload: new TextEncoder().encode(JSON.stringify(jsonPayload)),
    };

    try {
      await agentcoreClient
        .send(new InvokeAgentRuntimeCommand(input))
        .then((res) => {
          if (res.statusCode == 200) {
            res
              .response!.transformToString('utf8')
              .then((res) => addMessage(res, 'ai'));
          } else {
            console.log(res);
            addMessage('通信エラーが発生しました', 'ai');
          }
        });
    } catch (error) {
      console.log(error);
      addMessage('通信エラーが発生しました', 'ai');
    } finally {
      setLoading(false);
    }
  };

  return (
    <Stack
      sx={{
        p: 2,
      }}
    >
      <Box sx={{ display: 'flex', gap: 1 }}>
        <TextField
          fullWidth
          value={chatText}
          onChange={handleTextChange}
          placeholder="Minecraftの指示を入力してください..."
          disabled={loading}
          sx={{ bgcolor: 'white' }}
        />
        <Button
          variant="contained"
          onClick={handleSend}
          disabled={loading || !chatText.trim()}
          startIcon={
            loading ? (
              <CircularProgress size={16} sx={{ color: 'white' }} />
            ) : undefined
          }
          sx={{
            minWidth: 120,
            '&.Mui-disabled': {
              backgroundColor: loading ? 'primary.main' : undefined,
              color: loading ? 'white' : undefined,
              opacity: loading ? 0.8 : undefined,
            },
          }}
        >
          {loading ? '処理中...' : '送信'}
        </Button>
      </Box>

      <Box sx={{ flex: 1, overflow: 'auto' }}>
        <List>
          {messages.map((message) => (
            <ListItem
              key={message.id}
              sx={{
                justifyContent:
                  message.sender === 'user' ? 'flex-end' : 'flex-start',
                alignItems: 'flex-start',
                gap: 1,
              }}
            >
              {message.sender !== 'user' && (
                <EngineeringIcon sx={{ fontSize: 64, color: 'ivory' }} />
              )}
              <Paper
                sx={{
                  p: 1,
                  maxWidth: '70%',
                  minWidth: '70%',
                  bgcolor: 'white',
                }}
              >
                <Box>
                  <Markdown remarkPlugins={[remarkBreaks, remarkGfm]}>
                    {message.text}
                  </Markdown>
                  <Box
                    sx={{ fontSize: '0.75rem', color: 'text.secondary', mt: 1 }}
                  >
                    {message.timestamp.toLocaleTimeString()}
                  </Box>
                </Box>
              </Paper>
              {message.sender === 'user' && (
                <PersonIcon sx={{ fontSize: 64, color: 'ivory' }} />
              )}
            </ListItem>
          ))}
        </List>
      </Box>
    </Stack>
  );
};
export default Top;
