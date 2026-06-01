import React, { useState } from 'react';
import {
  Alert,
  AlertIcon,
  Box,
  Button,
  Checkbox,
  CheckboxGroup,
  FormControl,
  FormLabel,
  Heading,
  HStack,
  Input,
  Select,
  SimpleGrid,
  Text,
  VStack,
  useColorModeValue,
  useToast,
} from '@chakra-ui/react';
import { useNavigate } from 'react-router-dom';
import { launchScan } from 'api/vulnradar';
import LiveTerminal from 'components/vulnradar/LiveTerminal';

const toolOptions = [
  { label: 'Network', value: 'network' },
  { label: 'Web', value: 'web' },
  { label: 'SSL', value: 'ssl' },
  { label: 'DNS', value: 'dns' },
];

function CardBox({ children, ...props }) {
  const bg = useColorModeValue('white', 'navy.800');
  return (
    <Box bg={bg} borderRadius="20px" shadow="14px 17px 40px 4px rgba(112,144,176,0.08)" p={5} border="none" {...props}>
      {children}
    </Box>
  );
}

export default function ScanLauncher() {
  const [target, setTarget] = useState('');
  const [mode, setMode] = useState('safe');
  const [tools, setTools] = useState(['network', 'ssl']);
  const [scanId, setScanId] = useState('');
  const [summary, setSummary] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const toast = useToast();
  const navigate = useNavigate();
  const inputFocus = { boxShadow: '0 0 0 1px var(--chakra-colors-brand-400)' };

  const handleLaunch = async () => {
    if (!target.trim()) {
      setError('Enter a target IP, CIDR range, or URL.');
      return;
    }
    try {
      setLoading(true);
      setError('');
      setSummary(null);
      const response = await launchScan(target.trim(), mode, tools);
      setScanId(response.scan_id);
      toast({ title: 'Scan launched', description: response.message, status: 'success', duration: 4000 });
    } catch (err) {
      setError(err.message);
      toast({ title: 'Launch failed', description: err.message, status: 'error', duration: 6000 });
    } finally {
      setLoading(false);
    }
  };

  return (
    <Box pt={{ base: '130px', md: '80px', xl: '80px' }} maxW="1100px" mx="auto">
      <Box mb={6}>
        <Heading size="lg" fontWeight="800" letterSpacing="-0.03em">Launch Scan</Heading>
        <Text fontSize="sm" color="gray.500" mt={1}>Submit a target and watch live scanner output.</Text>
      </Box>

      <SimpleGrid columns={{ base: 1, lg: 2 }} gap={5}>
        <CardBox>
          <VStack align="stretch" spacing={4}>
            <FormControl isRequired>
              <FormLabel fontSize="xs" fontWeight="600" letterSpacing="0.08em" textTransform="uppercase" color="gray.500">Target</FormLabel>
              <Input
                value={target}
                onChange={(event) => setTarget(event.target.value)}
                placeholder="192.168.1.10 or https://example.com"
                borderRadius="16px"
                focusBorderColor="brand.400"
                _focus={inputFocus}
              />
            </FormControl>
            <FormControl>
              <FormLabel fontSize="xs" fontWeight="600" letterSpacing="0.08em" textTransform="uppercase" color="gray.500">Mode</FormLabel>
              <Select value={mode} onChange={(event) => setMode(event.target.value)} borderRadius="16px" focusBorderColor="brand.400" _focus={inputFocus}>
                <option value="safe">Safe</option>
                <option value="aggressive">Aggressive</option>
              </Select>
            </FormControl>
            <FormControl>
              <FormLabel fontSize="xs" fontWeight="600" letterSpacing="0.08em" textTransform="uppercase" color="gray.500">Tools</FormLabel>
              <CheckboxGroup value={tools} onChange={setTools}>
                <HStack spacing={4} flexWrap="wrap">
                  {toolOptions.map((tool) => <Checkbox key={tool.value} value={tool.value}>{tool.label}</Checkbox>)}
                </HStack>
              </CheckboxGroup>
            </FormControl>
            <Button colorScheme="brand" borderRadius="16px" fontWeight="700" onClick={handleLaunch} isLoading={loading}>Launch Scan</Button>
            {error ? <Alert status="error" borderRadius="16px" fontSize="sm"><AlertIcon />{error}</Alert> : null}
          </VStack>
        </CardBox>

        <VStack align="stretch" spacing={5}>
          <CardBox>
            <Text fontSize="xs" fontWeight="600" letterSpacing="0.08em" textTransform="uppercase" color="gray.500">Output</Text>
            <Heading size="md" fontWeight="700" letterSpacing="-0.01em" mt={1}>{scanId ? 'Scan running' : 'Ready to launch'}</Heading>
            <Text mt={2} fontSize="sm" color="gray.500" lineHeight="1.6">{scanId ? `Scan ID: ${scanId}` : 'Choose a target and start a security scan.'}</Text>
            {summary ? <Button mt={4} colorScheme="brand" borderRadius="16px" fontWeight="700" onClick={() => navigate(`/admin/reports/${scanId}`)}>Open report</Button> : null}
          </CardBox>
          <LiveTerminal scanId={scanId} onComplete={(data) => setSummary(data)} />
        </VStack>
      </SimpleGrid>
    </Box>
  );
}
