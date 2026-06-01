import React, { useEffect, useState } from 'react';
import { Box, HStack, Spinner, Text, keyframes } from '@chakra-ui/react';
import API_BASE from 'api/config';

const pulse = keyframes`
  0% { opacity: 1; }
  50% { opacity: 0.4; }
  100% { opacity: 1; }
`;

export default function AIStatusBadge() {
  const [status, setStatus] = useState('unavailable');

  useEffect(() => {
    let mounted = true;
    const checkStatus = async () => {
      try {
        const response = await fetch(`${API_BASE}/ai/status`);
        const data = await response.json();
        if (mounted) setStatus(data.status || 'unavailable');
      } catch {
        if (mounted) setStatus('unavailable');
      }
    };

    checkStatus();
    const interval = setInterval(checkStatus, 8000);
    return () => {
      mounted = false;
      clearInterval(interval);
    };
  }, []);

  if (status === 'ready') {
    return (
      <HStack spacing={2}>
        <Box w="7px" h="7px" borderRadius="full" bg="green.400" animation={`${pulse} 2s infinite`} />
        <Text fontSize="xs" color="green.500" fontWeight="600">Agent Ready</Text>
      </HStack>
    );
  }

  if (status === 'loading') {
    return (
      <HStack spacing={2}>
        <Spinner size="xs" color="orange.400" />
        <Text fontSize="xs" color="orange.500" fontWeight="600">Agent Loading</Text>
      </HStack>
    );
  }

  return (
    <HStack spacing={2}>
      <Box w="7px" h="7px" borderRadius="full" bg="red.400" />
      <Text fontSize="xs" color="red.400" fontWeight="600">Agent Offline</Text>
    </HStack>
  );
}
