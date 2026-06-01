import React, { useState } from 'react';
import {
  Box,
  Button,
  FormControl,
  FormLabel,
  Heading,
  HStack,
  Input,
  SimpleGrid,
  Text,
  VStack,
  useColorModeValue,
  useToast,
} from '@chakra-ui/react';
import { useUserPreferences } from 'contexts/UserPreferencesContext';

function CardBox({ children, ...props }) {
  const bg = useColorModeValue('white', 'navy.800');
  return (
    <Box bg={bg} borderRadius="22px" shadow="14px 17px 40px 4px rgba(112,144,176,0.08)" p={6} {...props}>
      {children}
    </Box>
  );
}

export default function Settings() {
  const { identity, saveIdentity, resetIdentity } = useUserPreferences();
  const [operatorName, setOperatorName] = useState(identity.operatorName || '');
  const [agentName, setAgentName] = useState(identity.agentName || 'VulnRadar AI');
  const toast = useToast();
  const muted = useColorModeValue('gray.500', 'gray.400');

  const handleSave = () => {
    saveIdentity({ operatorName, agentName });
    toast({ title: 'Identity saved', status: 'success' });
  };

  const handleReset = () => {
    resetIdentity();
    setOperatorName('');
    setAgentName('VulnRadar AI');
    toast({ title: 'Identity reset', description: 'The welcome modal will appear again.', status: 'info' });
  };

  return (
    <Box pt={{ base: '130px', md: '80px', xl: '80px' }} maxW="900px" mx="auto">
      <Heading size="lg" fontWeight="900" letterSpacing="-0.04em">Settings</Heading>
      <Text fontSize="sm" color={muted} mt={1} mb={6}>Manage local operator identity and agent display preferences.</Text>

      <SimpleGrid columns={{ base: 1, lg: 2 }} gap={5}>
        <CardBox>
          <VStack align="stretch" spacing={4}>
            <Heading size="sm">Identity</Heading>
            <FormControl isRequired>
              <FormLabel>Operator</FormLabel>
              <Input value={operatorName} onChange={(event) => setOperatorName(event.target.value)} placeholder="Operator name" />
            </FormControl>
            <FormControl>
              <FormLabel>Agent</FormLabel>
              <Input value={agentName} onChange={(event) => setAgentName(event.target.value)} placeholder="VulnRadar AI" />
            </FormControl>
            <HStack>
              <Button colorScheme="brand" onClick={handleSave} isDisabled={!operatorName.trim()}>Save</Button>
              <Button variant="outline" colorScheme="red" onClick={handleReset}>Reset onboarding</Button>
            </HStack>
          </VStack>
        </CardBox>

        <CardBox>
          <Heading size="sm" mb={3}>Current Display</Heading>
          <Text color={muted}>Operator: {identity.operatorName || 'Not set'}</Text>
          <Text color={muted}>Agent: {identity.agentName || 'VulnRadar AI'}</Text>
          <Text fontSize="sm" color={muted} mt={4}>
            These values are stored locally in `localStorage` and a same-site cookie for this browser.
          </Text>
        </CardBox>
      </SimpleGrid>
    </Box>
  );
}
