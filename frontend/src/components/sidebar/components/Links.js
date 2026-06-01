import React from 'react';
import { NavLink, useLocation } from 'react-router-dom';
import { Box, Text, useColorModeValue } from '@chakra-ui/react';

export function SidebarLinks({ routes }) {
  const location = useLocation();
  const activeBg = useColorModeValue('brand.50', 'navy.700');
  const activeColor = 'brand.400';
  const inactiveColor = 'gray.500';
  const hoverColor = useColorModeValue('gray.700', 'white');

  const activeRoutePath = (routePath) => {
    const normalizedPath = routePath.replace(/:\w+\?/g, '').replace(/:\w+/g, '').replace(/\/$/, '');
    const fullPath = `/admin${normalizedPath}`;
    if (routePath.includes(':')) {
      return location.pathname === fullPath || location.pathname.startsWith(`${fullPath}/`);
    }
    return location.pathname === fullPath;
  };

  return routes.filter((route) => route.layout === '/admin').map((route) => {
    const routePath = route.navPath || route.path;
    const active = activeRoutePath(routePath);
    return (
      <NavLink key={route.name} to={route.layout + routePath}>
        <Box
          borderLeft="3px solid"
          borderColor={active ? 'brand.400' : 'transparent'}
          bg={active ? activeBg : 'transparent'}
          color={active ? activeColor : inactiveColor}
          fontWeight={active ? '700' : '500'}
          borderRadius="0 14px 14px 0"
          py="12px"
          px="18px"
          mb="6px"
          _hover={{ color: hoverColor }}
        >
          <Text fontSize="sm">{route.name}</Text>
        </Box>
      </NavLink>
    );
  });
}

export default SidebarLinks;
