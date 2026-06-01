import React, { useEffect, useState } from 'react';
import {
  Button,
  FormControl,
  FormLabel,
  Input,
  Modal,
  ModalBody,
  ModalContent,
  ModalFooter,
  ModalHeader,
  ModalOverlay,
  Text,
  VStack,
} from '@chakra-ui/react';
import { useUserPreferences } from 'contexts/UserPreferencesContext';

export default function OnboardingModal() {
  const { identity, isOnboarded, saveIdentity } = useUserPreferences();
  const [operatorName, setOperatorName] = useState(identity.operatorName || '');
  const [agentName, setAgentName] = useState(identity.agentName || 'VulnRadar AI');

  useEffect(() => {
    setOperatorName(identity.operatorName || '');
    setAgentName(identity.agentName || 'VulnRadar AI');
  }, [identity]);

  const handleSave = () => {
    if (!operatorName.trim()) return;
    saveIdentity({ operatorName, agentName });
  };

  return (
    <Modal isOpen={!isOnboarded} closeOnEsc={false} closeOnOverlayClick={false} isCentered>
      <ModalOverlay bg="blackAlpha.700" backdropFilter="blur(8px)" />
      <ModalContent borderRadius="24px" bg="navy.800" color="white" border="1px solid" borderColor="whiteAlpha.200">
        <ModalHeader>
          Welcome to VulnRadar
          <Text fontSize="sm" color="gray.400" mt={2} fontWeight="500">
            What should I call you?
          </Text>
        </ModalHeader>
        <ModalBody>
          <VStack spacing={4}>
            <FormControl isRequired>
              <FormLabel>Operator name</FormLabel>
              <Input value={operatorName} onChange={(event) => setOperatorName(event.target.value)} placeholder="e.g. Sahil" />
            </FormControl>
            <FormControl>
              <FormLabel>AI agent display name</FormLabel>
              <Input value={agentName} onChange={(event) => setAgentName(event.target.value)} placeholder="VulnRadar AI" />
            </FormControl>
          </VStack>
        </ModalBody>
        <ModalFooter>
          <Button colorScheme="brand" borderRadius="14px" onClick={handleSave} isDisabled={!operatorName.trim()}>
            Enter Platform
          </Button>
        </ModalFooter>
      </ModalContent>
    </Modal>
  );
}
