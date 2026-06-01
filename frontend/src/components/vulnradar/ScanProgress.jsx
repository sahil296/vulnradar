import { Box, Code, HStack, Progress, Text, VStack, useColorModeValue } from '@chakra-ui/react';
import { useEffect, useRef, useState } from 'react';
import { createWebSocket } from '../../api/vulnradar';

export default function ScanProgress({ scanId, onComplete }) {
  const [events, setEvents] = useState([]);
  const [progress, setProgress] = useState(0);
  const [status, setStatus] = useState('connecting');
  const panelBg = useColorModeValue('gray.50', 'navy.700');
  const onCompleteRef = useRef(onComplete);

  useEffect(() => {
    onCompleteRef.current = onComplete;
  }, [onComplete]);

  useEffect(() => {
    if (!scanId) return undefined;
    setStatus('running');
    setEvents([]);
    setProgress(0);

    const socket = createWebSocket(scanId, (event) => {
      setEvents((current) => [...current, event]);
      setProgress(event.progress ?? 0);
      if (event.event === 'complete') {
        setStatus('complete');
        onCompleteRef.current?.(event);
      }
      if (event.event === 'error') {
        setStatus('error');
      }
    });

    socket.onopen = () => setStatus('running');
    socket.onerror = () => setStatus('error');
    return () => socket.close();
  }, [scanId]);

  return (
    <VStack align='stretch' spacing='3' borderWidth='1px' borderRadius='20px' p='4' bg={panelBg}>
      <HStack justify='space-between'>
        <Text fontWeight='700'>Live Scan Progress</Text>
        <Text fontSize='sm' color='secondaryGray.500'>{scanId || 'No active scan'}</Text>
      </HStack>
      <Progress value={progress} size='sm' borderRadius='full' colorScheme={status === 'error' ? 'red' : status === 'complete' ? 'green' : 'teal'} isAnimated={status === 'running'} hasStripe />
      <Box maxH='260px' overflowY='auto' borderRadius='16px' bg='navy.900' p='4'>
        {events.length === 0 ? <Text fontSize='sm' color='whiteAlpha.700'>Waiting for WebSocket events...</Text> : events.map((item, index) => (
          <Code key={`${item.event}-${index}`} display='block' mb='2' fontSize='xs' color={item.event === 'error' ? 'red.300' : item.event === 'complete' ? 'green.300' : 'cyan.300'} bg='transparent'>
            [{String(item.event || 'event').toUpperCase()}] {item.message}
          </Code>
        ))}
      </Box>
    </VStack>
  );
}
