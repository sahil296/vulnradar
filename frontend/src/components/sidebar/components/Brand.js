import React from 'react';
import { Box, Flex, HStack, Text, useColorModeValue } from '@chakra-ui/react';
import { HSeparator } from 'components/separator/Separator';

export function SidebarBrand() {
  const logoColor = useColorModeValue('gray.800', 'white');
  const subColor = useColorModeValue('gray.500', 'whiteAlpha.700');

  return (
    <Flex align="center" direction="column">
      <HStack spacing="12px" my="28px">
        <Box color="brand.400">
          <svg width="32" height="32" viewBox="0 0 32 32" fill="none">
            <circle cx="16" cy="16" r="14" stroke="currentColor" strokeWidth="2" />
            <circle cx="16" cy="16" r="9" stroke="currentColor" strokeWidth="1.5" opacity="0.6" />
            <circle cx="16" cy="16" r="4" stroke="currentColor" strokeWidth="1.5" opacity="0.3" />
            <line x1="16" y1="16" x2="28" y2="8" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
            <circle cx="22" cy="10" r="2.5" fill="currentColor" />
          </svg>
        </Box>
        <Flex direction="column" gap="2px">
          <Text fontWeight="800" fontSize="lg" letterSpacing="-0.03em" color={logoColor} lineHeight="1">VulnRadar</Text>
          <Text fontSize="xs" color={subColor}>Security Intelligence</Text>
        </Flex>
      </HStack>
      <HSeparator mb="20px" />
    </Flex>
  );
}

export default SidebarBrand;
