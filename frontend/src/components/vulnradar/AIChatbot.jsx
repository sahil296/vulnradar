import React, { useEffect, useRef, useState } from 'react';
import {
  Box,
  HStack,
  Progress,
  Tag,
  Text,
  Textarea,
  VStack,
  Wrap,
  WrapItem,
  keyframes,
  useColorModeValue,
} from '@chakra-ui/react';
import API_BASE from 'api/config';
import { useUserPreferences } from 'contexts/UserPreferencesContext';

const slideUp = keyframes`
  from { transform: translateY(20px); opacity: 0; }
  to { transform: translateY(0); opacity: 1; }
`;

const bounce = keyframes`
  0%, 100% { transform: translateY(0); }
  50% { transform: translateY(-7px); }
`;

const pulse = keyframes`
  0% { opacity: 1; }
  50% { opacity: 0.45; }
  100% { opacity: 1; }
`;

const quickReplies = [
  'What are my critical vulnerabilities?',
  'What should I fix first?',
  'Explain the highest risk finding',
  'Am I vulnerable to ransomware?',
];

function ChatIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="currentColor" width="24" height="24">
      <path d="M20 2H4c-1.1 0-2 .9-2 2v18l4-4h14c1.1 0 2-.9 2-2V4c0-1.1-.9-2-2-2z" />
    </svg>
  );
}

function ShieldIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="currentColor" width="18" height="18">
      <path d="M12 1L3 5v6c0 5.55 3.84 10.74 9 12 5.16-1.26 9-6.45 9-12V5l-9-4z" />
    </svg>
  );
}

function SendIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="currentColor" width="16" height="16">
      <path d="M2 21l21-9L2 3v7l15 2-15 2v7z" />
    </svg>
  );
}

function CloseIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" width="18" height="18">
      <path d="M18 6L6 18M6 6l12 12" />
    </svg>
  );
}

function getScanId() {
  const hash = window.location.hash;
  const hashMatch = hash.match(/reports\/([a-f0-9-]{36})/);
  if (hashMatch) return hashMatch[1];
  const pathMatch = window.location.pathname.match(/reports\/([a-f0-9-]{36})/);
  return pathMatch ? pathMatch[1] : null;
}

function timeAgo(date) {
  const secs = Math.floor((new Date() - date) / 1000);
  if (secs < 60) return 'just now';
  if (secs < 3600) return `${Math.floor(secs / 60)}m ago`;
  return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
}

function TypingDots() {
  return (
    <HStack spacing={1} py={1}>
      {[0, 1, 2].map((index) => (
        <Box
          key={index}
          w="6px"
          h="6px"
          borderRadius="full"
          bg="gray.400"
          animation={`${bounce} 0.5s infinite`}
          sx={{ animationDelay: `${index * 0.15}s` }}
        />
      ))}
    </HStack>
  );
}

export default function AIChatbot() {
  const { identity } = useUserPreferences();
  const operatorName = identity.operatorName || 'Operator';
  const agentName = identity.agentName || 'VulnRadar AI';
  const [isOpen, setIsOpen] = useState(false);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [aiStatus, setAiStatus] = useState('unavailable');
  const [visibleCount, setVisibleCount] = useState(50);
  const messagesEndRef = useRef(null);
  const inputRef = useRef(null);
  const statusPollRef = useRef(null);
  const panelBg = useColorModeValue('white', 'navy.800');
  const panelBorder = useColorModeValue('gray.100', 'navy.600');
  const messageBg = useColorModeValue('gray.50', 'navy.900');
  const aiBubbleBg = useColorModeValue('white', 'navy.700');
  const aiText = useColorModeValue('gray.800', 'gray.100');
  const inputBg = useColorModeValue('gray.50', 'navy.700');
  const inputBorder = useColorModeValue('gray.200', 'navy.600');
  const codeBg = useColorModeValue('gray.100', 'navy.900');
  const canSend = input.trim() && !loading && aiStatus === 'ready';

  const checkStatus = async () => {
    try {
      const response = await fetch(`${API_BASE}/ai/status`);
      const data = await response.json();
      setAiStatus(data.status || 'unavailable');
      return data.status || 'unavailable';
    } catch {
      setAiStatus('unavailable');
      return 'unavailable';
    }
  };

  useEffect(() => {
    checkStatus();
    statusPollRef.current = setInterval(checkStatus, 8000);
    return () => clearInterval(statusPollRef.current);
  }, []);

  useEffect(() => {
    const handlePrefill = (event) => {
      setInput(event.detail?.message || '');
      setIsOpen(true);
    };
    window.addEventListener('vulnradar-ai-prefill', handlePrefill);
    return () => window.removeEventListener('vulnradar-ai-prefill', handlePrefill);
  }, []);

  useEffect(() => {
    if (!isOpen) return;
    setTimeout(() => inputRef.current?.focus(), 300);
    if (messages.length > 0) return;

    const greetings = {
      ready: `Hi ${operatorName}, I'm ${agentName}. Ask me anything about your vulnerabilities, CVEs, or how to fix them. I can use scan context when you open me from a report.`,
      loading: 'The configured Custom Agent model is not ready yet. Check the model provider and selected model.',
      unavailable: 'Custom Agent is offline. Check the backend, model provider, and runner services.',
    };
    setMessages([{
      id: Date.now(),
      role: 'ai',
      text: greetings[aiStatus] || greetings.unavailable,
      time: new Date(),
      showChips: aiStatus === 'ready',
    }]);
  }, [agentName, aiStatus, isOpen, messages.length, operatorName]);

  useEffect(() => {
    if (aiStatus === 'ready' && messages.length > 0 && messages[messages.length - 1]?.text?.includes('downloading my AI model')) {
      setMessages((prev) => [...prev, {
        id: Date.now(),
        role: 'ai',
        text: 'AI model ready. Ask away.',
        time: new Date(),
        showChips: true,
      }]);
    }
  }, [aiStatus, messages]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  useEffect(() => {
    if (!isOpen) return undefined;
    const onKey = (event) => {
      if (event.key === 'Escape') setIsOpen(false);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [isOpen]);

  const streamWords = (fullText, messageId) => {
    const words = fullText.split(' ');
    let index = 0;
    const interval = setInterval(() => {
      if (index >= words.length) {
        clearInterval(interval);
        setMessages((prev) => prev.map((message) => (
          message.id === messageId ? { ...message, streaming: false } : message
        )));
        setLoading(false);
        return;
      }
      setMessages((prev) => prev.map((message) => (
        message.id === messageId
          ? { ...message, text: words.slice(0, index + 1).join(' ') }
          : message
      )));
      index += 1;
    }, 40);
  };

  const sendMessage = async (messageOverride) => {
    const outgoing = (messageOverride || input).trim();
    if (!outgoing || loading || aiStatus !== 'ready') return;

    const userMsg = { id: Date.now(), role: 'user', text: outgoing, time: new Date() };
    const aiMsgId = Date.now() + 1;
    const aiMsg = { id: aiMsgId, role: 'ai', text: '', time: new Date(), streaming: true };

    setMessages((prev) => [...prev, userMsg, aiMsg].slice(-100));
    setInput('');
    setLoading(true);

    try {
      const scanId = getScanId();
      const response = await fetch(`${API_BASE}/ai/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          message: outgoing,
          ...(scanId && { scan_id: scanId }),
        }),
      });
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.detail || 'Backend rejected the chat request.');
      }
      streamWords(data.response || 'Sorry, I could not generate a response.', aiMsgId);
    } catch (error) {
      setMessages((prev) => prev.map((message) => (
        message.id === aiMsgId
          ? { ...message, text: `I could not reach the AI chat API: ${error.message}. Check backend health and model provider status.`, streaming: false }
          : message
      )));
      setLoading(false);
    }
  };

  const handleKeyDown = (event) => {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault();
      sendMessage();
    }
    if (event.key === 'Escape') setIsOpen(false);
  };

  const hasUserMessage = messages.some((message) => message.role === 'user');
  const visibleMessages = messages.slice(-visibleCount);

  return (
    <>
      {isOpen ? (
        <Box
          position="fixed"
          bottom="80px"
          right={{ base: 3, sm: 6 }}
          width={{ base: 'calc(100vw - 24px)', sm: '370px' }}
          height="540px"
          borderRadius="24px"
          overflow="hidden"
          shadow="0 25px 60px rgba(0,0,0,0.2)"
          bg={panelBg}
          border="1px solid"
          borderColor={panelBorder}
          display="flex"
          flexDirection="column"
          animation={`${slideUp} 0.25s ease-out`}
          zIndex={1000}
        >
          <Box background="linear-gradient(135deg, var(--chakra-colors-brand-400) 0%, var(--chakra-colors-brand-600) 100%)" px={4} py={3} flexShrink={0}>
            <HStack justify="space-between">
              <HStack spacing={3}>
                <Box w="32px" h="32px" borderRadius="10px" bg="whiteAlpha.200" display="flex" alignItems="center" justifyContent="center" color="white">
                  <ShieldIcon />
                </Box>
                <VStack spacing={0} align="start">
                  <Text fontWeight="700" fontSize="sm" color="white">{agentName}</Text>
                  <HStack spacing={1}>
                    <Box
                      w="6px"
                      h="6px"
                      borderRadius="full"
                      bg={aiStatus === 'ready' ? 'green.400' : aiStatus === 'loading' ? 'yellow.400' : 'red.400'}
                      animation={aiStatus === 'loading' ? `${pulse} 1.5s infinite` : undefined}
                    />
                    <Text fontSize="xs" color="whiteAlpha.800">
                      {aiStatus === 'ready' ? 'Online' : aiStatus === 'loading' ? 'Downloading model...' : 'Offline'}
                    </Text>
                  </HStack>
                </VStack>
              </HStack>
              <Box as="button" color="white" p={2} borderRadius="10px" onClick={() => setIsOpen(false)} _hover={{ bg: 'whiteAlpha.200' }}>
                <CloseIcon />
              </Box>
            </HStack>
          </Box>

          <Box flex={1} overflowY="auto" p={4} bg={messageBg} display="flex" flexDirection="column" gap={3}>
            {messages.length > visibleCount ? (
              <Box as="button" alignSelf="center" fontSize="xs" color="brand.400" fontWeight="700" onClick={() => setVisibleCount((current) => current + 20)}>
                Load earlier
              </Box>
            ) : null}
            {visibleMessages.map((message) => {
              const isUser = message.role === 'user';
              const showDots = loading && message.streaming && !message.text;
              return (
                <Box key={message.id} alignSelf={isUser ? 'flex-end' : 'flex-start'} maxW={isUser ? '80%' : '85%'}>
                  <Box
                    bg={isUser ? 'linear-gradient(135deg, var(--chakra-colors-brand-400), var(--chakra-colors-brand-600))' : aiBubbleBg}
                    borderRadius={isUser ? '18px 4px 18px 18px' : '4px 18px 18px 18px'}
                    px={3}
                    py={2}
                    shadow={isUser ? 'none' : 'sm'}
                    fontSize="sm"
                    lineHeight="1.6"
                    color={isUser ? 'white' : aiText}
                    whiteSpace="pre-wrap"
                  >
                    {showDots ? <TypingDots /> : message.text}
                    {aiStatus === 'loading' && message.text?.includes('downloading my AI model') ? <Progress isIndeterminate colorScheme="orange" mt={2} borderRadius="full" /> : null}
                    {aiStatus === 'unavailable' && message.text?.includes('docker-compose up -d') ? (
                      <Box mt={2} p={2} borderRadius="10px" bg={codeBg} fontFamily="'JetBrains Mono','Courier New',monospace" fontSize="xs">
                        docker-compose up -d
                      </Box>
                    ) : null}
                  </Box>
                  <Text fontSize="10px" color="gray.400" mt={1} textAlign={isUser ? 'right' : 'left'}>
                    {timeAgo(message.time)}
                  </Text>
                </Box>
              );
            })}
            <Box ref={messagesEndRef} />
          </Box>

          {messages.some((message) => message.showChips) && !hasUserMessage ? (
            <Wrap spacing={2} px={4} pb={2} bg={messageBg}>
              {quickReplies.map((question) => (
                <WrapItem key={question}>
                  <Tag
                    size="sm"
                    colorScheme="brand"
                    variant="subtle"
                    borderRadius="full"
                    cursor="pointer"
                    fontSize="xs"
                    _hover={{ bg: 'brand.100' }}
                    onClick={() => {
                      setInput(question);
                      inputRef.current?.focus();
                    }}
                  >
                    {question}
                  </Tag>
                </WrapItem>
              ))}
            </Wrap>
          ) : null}

          <Box borderTop="1px solid" borderColor={inputBorder} px={3} py={3} bg={panelBg} flexShrink={0}>
            <HStack spacing={2} align="flex-end">
              <Textarea
                ref={inputRef}
                flex={1}
                minH="38px"
                maxH="96px"
                resize="none"
                borderRadius="14px"
                fontSize="sm"
                border="1px solid"
                borderColor={inputBorder}
                _focus={{ borderColor: 'brand.400', boxShadow: '0 0 0 1px var(--chakra-colors-brand-400)' }}
                bg={inputBg}
                placeholder={aiStatus === 'ready' ? 'Ask about your vulnerabilities...' : 'AI is not ready yet'}
                rows={1}
                value={input}
                onChange={(event) => setInput(event.target.value)}
                onKeyDown={handleKeyDown}
              />
              <Box
                as="button"
                w="36px"
                h="36px"
                borderRadius="full"
                flexShrink={0}
                bg={canSend ? 'brand.400' : 'gray.200'}
                color="white"
                cursor={canSend ? 'pointer' : 'not-allowed'}
                display="flex"
                alignItems="center"
                justifyContent="center"
                transition="all 0.15s"
                onClick={() => sendMessage()}
              >
                <SendIcon />
              </Box>
            </HStack>
          </Box>
        </Box>
      ) : null}

      <Box
        position="fixed"
        bottom={6}
        right={6}
        zIndex={1000}
        w="52px"
        h="52px"
        borderRadius="full"
        background="linear-gradient(135deg, var(--chakra-colors-brand-400), var(--chakra-colors-brand-600))"
        shadow="0 8px 32px rgba(117,81,255,0.35)"
        cursor="pointer"
        display="flex"
        alignItems="center"
        justifyContent="center"
        color="white"
        transition="all 0.2s ease"
        _hover={{ transform: 'scale(1.08)', shadow: '0 12px 40px rgba(117,81,255,0.5)' }}
        _active={{ transform: 'scale(0.95)' }}
        onClick={() => setIsOpen((current) => !current)}
      >
        <ChatIcon />
        {aiStatus === 'ready' && !isOpen ? (
          <Box position="absolute" top="2px" right="2px" w="12px" h="12px" borderRadius="full" bg="green.400" border="2px solid white" />
        ) : null}
      </Box>
    </>
  );
}
