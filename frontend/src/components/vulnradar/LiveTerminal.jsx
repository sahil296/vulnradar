import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Badge, Box, HStack, Progress, Text, keyframes, useColorModeValue } from '@chakra-ui/react';
import API_BASE from 'api/config';

const blink = keyframes`
  50% { opacity: 0; }
`;

function socketUrl(scanId) {
  const url = new URL(API_BASE);
  url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:';
  return `${url.origin}/ws/${scanId}`;
}

function lineStyle(line) {
  const value = line.toUpperCase();
  if (value.includes('[ERROR]')) return { color: 'red.500' };
  if (value.includes('[COMPLETE]')) return { color: 'green.300', fontWeight: 'bold' };
  if (value.includes('[AI]') || value.includes('[AGENT]')) return { color: 'cyan.300' };
  if (value.includes('CRITICAL') || value.includes('HIGH')) return { color: 'red.400' };
  if (value.includes('MEDIUM')) return { color: 'yellow.300' };
  return { color: '#00ff41' };
}

function toolName(payload) {
  const event = String(payload?.event || '').toLowerCase();
  const message = String(payload?.message || '').toLowerCase();
  if (message.includes('network') || message.includes('nmap')) return 'NMAP';
  if (message.includes('web') || message.includes('nikto')) return 'NIKTO';
  if (message.includes('ssl')) return 'SSLSCAN';
  if (message.includes('dns')) return 'DNSRECON';
  if (event.includes('agent')) return 'AGENT';
  if (event === 'complete') return 'COMPLETE';
  if (event === 'error') return 'ERROR';
  return 'TERMINAL';
}

export default function LiveTerminal({ scanId, onComplete }) {
  const [lines, setLines] = useState([]);
  const [activeTool, setActiveTool] = useState('TERMINAL');
  const [progress, setProgress] = useState(0);
  const [status, setStatus] = useState('idle');
  const scrollRef = useRef(null);
  const onCompleteRef = useRef(onComplete);
  const cardBg = useColorModeValue('white', 'navy.800');
  const chromeBg = useColorModeValue('gray.100', 'navy.600');
  const chromeHover = useColorModeValue('gray.200', 'navy.500');
  const divider = useColorModeValue('gray.200', 'navy.600');

  useEffect(() => {
    onCompleteRef.current = onComplete;
  }, [onComplete]);

  const addLine = useCallback((line) => {
    setLines((current) => [...current, line]);
  }, []);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [lines]);

  useEffect(() => {
    if (!scanId) {
      setLines([]);
      setProgress(0);
      setStatus('idle');
      setActiveTool('TERMINAL');
      return undefined;
    }

    setLines([`[INFO] Connecting to scan ${scanId}`]);
    setProgress(0);
    setStatus('running');
    setActiveTool('CONNECTING');

    const socket = new WebSocket(socketUrl(scanId));
    socket.onopen = () => addLine('[INFO] Live stream connected');
    socket.onerror = () => {
      setStatus('error');
      setActiveTool('ERROR');
      addLine('[ERROR] WebSocket connection failed');
    };
    socket.onmessage = async (event) => {
      let payload;
      try {
        payload = JSON.parse(event.data);
      } catch {
        payload = { event: 'message', message: event.data };
      }

      const tool = toolName(payload);
      setActiveTool(tool);
      setProgress((current) => Number(payload.progress ?? current ?? 0));
      addLine(`[${tool}] [${String(payload.event || 'event').toUpperCase()}] ${payload.message || JSON.stringify(payload)}`);

      try {
        const params = new URLSearchParams({
          event: payload.event || 'message',
          data: JSON.stringify(payload),
        });
        const response = await fetch(`${API_BASE}/ai/commentary?${params.toString()}`);
        const data = await response.json();
        if (data.commentary) addLine(`[AI] ${data.commentary}`);
      } catch {
        addLine('[AI] Commentary unavailable');
      }

      if (payload.event === 'complete') {
        setStatus('complete');
        setProgress(100);
        onCompleteRef.current?.(payload);
      }
      if (payload.event === 'error') {
        setStatus('error');
      }
    };
    socket.onclose = () => addLine('[INFO] Stream closed');

    return () => socket.close();
  }, [addLine, scanId]);

  const copyOutput = async () => {
    try {
      await navigator.clipboard.writeText(lines.join('\n'));
    } catch {
      addLine('[INFO] Clipboard unavailable');
    }
  };

  const statusLabel = status === 'idle' ? 'waiting' : status === 'complete' ? 'scan complete' : status === 'error' ? 'error' : 'running';

  return (
    <Box bg={cardBg} borderRadius="20px" p={4} shadow="14px 17px 40px 4px rgba(112,144,176,0.08)" border="none">
      <HStack justify="space-between" mb={3}>
        <HStack spacing={3}>
          <HStack spacing={1}>
            <Box w="12px" h="12px" borderRadius="full" bg="red.400" />
            <Box w="12px" h="12px" borderRadius="full" bg="yellow.400" />
            <Box w="12px" h="12px" borderRadius="full" bg="green.400" />
          </HStack>
          <Box w="1px" h="16px" bg={divider} mx={1} />
          {activeTool ? (
            <Badge colorScheme="teal" borderRadius="full" fontSize="xs" fontFamily="'JetBrains Mono','Courier New',monospace" px={3} fontWeight="700">
              {activeTool}
            </Badge>
          ) : null}
        </HStack>
        <Box
          as="button"
          onClick={copyOutput}
          px={3}
          py={1}
          borderRadius="8px"
          fontSize="xs"
          bg={chromeBg}
          color="gray.500"
          cursor="pointer"
          _hover={{ bg: chromeHover }}
        >
          Copy
        </Box>
      </HStack>

      <Box
        bg="#0d1117"
        borderRadius="12px"
        h="380px"
        overflowY="auto"
        ref={scrollRef}
        p={4}
        fontFamily="'JetBrains Mono','Courier New',monospace"
        fontSize="12px"
      >
        {lines.length === 0 ? (
          <Box mb="1px" lineHeight="1.6" color="#00ff41">Waiting for scan to start...</Box>
        ) : lines.map((line, index) => (
          <Box key={`${line}-${index}`} mb="1px" lineHeight="1.6" whiteSpace="pre-wrap" {...lineStyle(line)}>
            {line}
          </Box>
        ))}
        <Box display="inline-block" w="8px" h="14px" bg="#00ff41" verticalAlign="middle" ml="2px" animation={`${blink} 1s step-end infinite`} />
      </Box>

      <Progress mt={3} value={progress} size="sm" borderRadius="full" colorScheme={status === 'complete' ? 'green' : status === 'error' ? 'red' : 'teal'} />
      <HStack justify="space-between" mt={1}>
        <Text fontSize="xs" color="gray.500">{progress}% complete</Text>
        <Text fontSize="xs" color="gray.400">{statusLabel}</Text>
      </HStack>
    </Box>
  );
}
