import { Card, CardBody, Flex, Heading, Text, useColorModeValue } from '@chakra-ui/react';

export default function StatCard({ label, value, helperText, icon, accent = 'brand.500' }) {
  const bg = useColorModeValue('white', 'navy.700');

  return (
    <Card bg={bg} borderRadius='20px' boxShadow='sm'>
      <CardBody>
        <Flex justify='space-between' align='flex-start' gap='3'>
          <Flex direction='column' gap='1'>
            <Text fontSize='sm' color='secondaryGray.500'>{label}</Text>
            <Heading size='md'>{value}</Heading>
            {helperText ? <Text fontSize='sm' color='secondaryGray.500'>{helperText}</Text> : null}
          </Flex>
          {icon ? <Flex align='center' justify='center' w='44px' h='44px' rounded='14px' bg={accent} color='white'>{icon}</Flex> : null}
        </Flex>
      </CardBody>
    </Card>
  );
}
