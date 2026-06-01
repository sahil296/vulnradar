import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Alert,
  AlertIcon,
  Badge,
  Box,
  Button,
  Divider,
  FormControl,
  FormLabel,
  HStack,
  Heading,
  Input,
  SimpleGrid,
  Spinner,
  Text,
  Textarea,
  VStack,
  useColorModeValue,
  useToast,
} from '@chakra-ui/react';
import {
  approveAgentAction,
  createAgentSession,
  getAgentDashboard,
  rejectAgentAction,
  saveAgentScope,
  sendAgentMessage,
} from 'api/vulnradar';

const lines = (value) => value.split('\n').map((item) => item.trim()).filter(Boolean);

function statusScheme(status) {
  if (status === 'completed' || status === 'ready') return 'green';
  if (status === 'running' || status === 'queued' || status === 'approved') return 'blue';
  if (status === 'blocked' || status === 'failed' || status === 'unavailable') return 'red';
  if (status === 'proposed') return 'orange';
  return 'gray';
}

function ActionItem({ action, onApprove, onReject, busy }) {
  const allowed = action.policy_result?.allowed && action.status === 'proposed';
  return (
    <Box borderWidth="1px" borderColor="gray.100" borderRadius="12px" p={3}>
      <HStack justify="space-between" align="start" spacing={3}>
        <VStack align="start" spacing={1} flex={1}>
          <HStack spacing={2} flexWrap="wrap">
            <Badge colorScheme={action.kind === 'install' ? 'purple' : 'blue'}>{action.kind}</Badge>
            <Badge colorScheme={statusScheme(action.status)}>{action.status}</Badge>
            <Badge colorScheme={action.risk_level === 'high' ? 'red' : 'gray'}>{action.risk_level}</Badge>
          </HStack>
          <Text fontSize="sm" fontWeight="700" noOfLines={2}>{action.reason || action.command}</Text>
          <Text fontSize="xs" color="gray.500" fontFamily="mono" whiteSpace="pre-wrap">{action.command}</Text>
          <Text fontSize="xs" color={allowed ? 'green.500' : 'red.400'}>
            {action.policy_result?.reason || 'No policy result'}
          </Text>
        </VStack>
        <VStack spacing={2} minW="92px">
          <Button size="xs" colorScheme="green" w="full" isDisabled={!allowed} isLoading={busy === action.id} onClick={() => onApprove(action.id)}>
            Approve
          </Button>
          <Button size="xs" variant="ghost" colorScheme="red" w="full" isDisabled={action.status !== 'proposed'} onClick={() => onReject(action.id)}>
            Reject
          </Button>
        </VStack>
      </HStack>
    </Box>
  );
}

export default function AgentConsole({ aiStatus }) {
  const [dashboard, setDashboard] = useState(null);
  const [session, setSession] = useState(null);
  const [input, setInput] = useState('');
  const [scopeName, setScopeName] = useState('Manual bug bounty scope');
  const [inScope, setInScope] = useState('');
  const [exclusions, setExclusions] = useState('');
  const [rateLimits, setRateLimits] = useState('');
  const [proofRules, setProofRules] = useState('');
  const [notes, setNotes] = useState('');
  const [loading, setLoading] = useState(true);
  const [sending, setSending] = useState(false);
  const [savingScope, setSavingScope] = useState(false);
  const [busyAction, setBusyAction] = useState('');
  const toast = useToast();
  const panelBg = useColorModeValue('white', 'navy.800');
  const softBg = useColorModeValue('gray.50', 'navy.900');

  const loadDashboard = useCallback(async () => {
    const data = await getAgentDashboard();
    setDashboard(data);
    if (data.active_scope) {
      setScopeName(data.active_scope.name || 'Manual bug bounty scope');
      setInScope((data.active_scope.in_scope || []).join('\n'));
      setExclusions((data.active_scope.exclusions || []).join('\n'));
      setRateLimits(data.active_scope.rate_limits || '');
      setProofRules(data.active_scope.proof_rules || '');
      setNotes(data.active_scope.notes || '');
    }
    if (!session && data.sessions?.[0]) setSession(data.sessions[0]);
    return data;
  }, [session]);

  useEffect(() => {
    (async () => {
      try {
        const data = await loadDashboard();
        if (!data.sessions?.length) {
          setSession(await createAgentSession());
          await loadDashboard();
        }
      } catch (error) {
        toast({ title: 'Agent unavailable', description: error.message, status: 'error' });
      } finally {
        setLoading(false);
      }
    })();
  }, [loadDashboard, toast]);

  const messages = useMemo(() => session?.messages || [], [session]);
  const activeScope = dashboard?.active_scope;
  const actions = dashboard?.actions || [];
  const jobs = dashboard?.jobs || [];
  const artifacts = dashboard?.artifacts || [];
  const toolInstalls = dashboard?.tool_installs || [];

  const handleScopeSave = async () => {
    try {
      setSavingScope(true);
      const saved = await saveAgentScope({
        session_id: session?.id || null,
        name: scopeName,
        in_scope: lines(inScope),
        exclusions: lines(exclusions),
        rate_limits: rateLimits || null,
        allowed_validation_depth: 'proof-only',
        proof_rules: proofRules || null,
        notes: notes || null,
      });
      setDashboard((prev) => ({ ...(prev || {}), active_scope: saved }));
      toast({ title: 'Scope saved', description: 'Agent actions will be checked against this scope.', status: 'success' });
    } catch (error) {
      toast({ title: 'Scope save failed', description: error.message, status: 'error' });
    } finally {
      setSavingScope(false);
    }
  };

  const handleSend = async () => {
    if (!input.trim() || !session?.id) return;
    try {
      setSending(true);
      const result = await sendAgentMessage(session.id, input.trim(), activeScope?.id);
      setInput('');
      setSession(result.session);
      await loadDashboard();
    } catch (error) {
      toast({ title: 'Agent message failed', description: error.message, status: 'error' });
    } finally {
      setSending(false);
    }
  };

  const handleApprove = async (actionId) => {
    try {
      setBusyAction(actionId);
      await approveAgentAction(actionId);
      await loadDashboard();
      toast({ title: 'Action queued', status: 'success' });
    } catch (error) {
      toast({ title: 'Approval failed', description: error.message, status: 'error' });
    } finally {
      setBusyAction('');
    }
  };

  const handleReject = async (actionId) => {
    try {
      setBusyAction(actionId);
      await rejectAgentAction(actionId);
      await loadDashboard();
    } catch (error) {
      toast({ title: 'Reject failed', description: error.message, status: 'error' });
    } finally {
      setBusyAction('');
    }
  };

  if (loading) {
    return <Box bg={panelBg} borderRadius="20px" p={6}><Spinner size="sm" color="brand.400" /> <Text as="span" ml={2}>Loading agent...</Text></Box>;
  }

  return (
    <Box bg={panelBg} borderRadius="20px" p={5} shadow="14px 17px 40px 4px rgba(112,144,176,0.08)">
      <HStack justify="space-between" mb={4} align="start">
        <VStack align="start" spacing={0}>
          <Heading size="md" fontWeight="800">Custom Agent</Heading>
          <Text fontSize="sm" color="gray.500">Research, tool installs, and proof-only validation with approval gates.</Text>
        </VStack>
        <HStack spacing={2} flexWrap="wrap" justify="end">
          <Badge colorScheme={statusScheme(aiStatus)}>{aiStatus || 'unknown'}</Badge>
          <Badge colorScheme={activeScope ? 'green' : 'red'}>{activeScope ? 'Scope Loaded' : 'No Scope'}</Badge>
          <Badge colorScheme="blue">Linux Runner</Badge>
        </HStack>
      </HStack>

      {!activeScope ? (
        <Alert status="warning" borderRadius="14px" fontSize="sm" mb={4}>
          <AlertIcon /> Save an authorized bug bounty scope before approving active validation.
        </Alert>
      ) : null}

      <SimpleGrid columns={{ base: 1, xl: 3 }} spacing={4}>
        <VStack align="stretch" spacing={3}>
          <Box bg={softBg} borderRadius="14px" p={3} maxH="360px" overflowY="auto">
            {messages.length === 0 ? (
              <Text fontSize="sm" color="gray.500">Ask for research, a validation plan, or a tool install proposal.</Text>
            ) : messages.map((message, index) => (
              <Box key={`${message.created_at}-${index}`} mb={3}>
                <Badge mb={1} colorScheme={message.role === 'user' ? 'brand' : 'purple'}>{message.role}</Badge>
                <Text fontSize="sm" whiteSpace="pre-wrap">{message.content}</Text>
              </Box>
            ))}
          </Box>
          <Textarea value={input} onChange={(event) => setInput(event.target.value)} placeholder="Example: validate headers for https://target.example or install jq" borderRadius="14px" minH="96px" />
          <Button colorScheme="brand" borderRadius="14px" isLoading={sending} onClick={handleSend}>Send to Agent</Button>
        </VStack>

        <VStack align="stretch" spacing={3}>
          <Heading size="sm">Scope</Heading>
          <Input value={scopeName} onChange={(event) => setScopeName(event.target.value)} borderRadius="12px" />
          <FormControl>
            <FormLabel fontSize="xs" color="gray.500">In Scope</FormLabel>
            <Textarea value={inScope} onChange={(event) => setInScope(event.target.value)} placeholder={'example.com\n*.example.com\n192.0.2.0/24'} borderRadius="12px" minH="88px" />
          </FormControl>
          <FormControl>
            <FormLabel fontSize="xs" color="gray.500">Exclusions</FormLabel>
            <Textarea value={exclusions} onChange={(event) => setExclusions(event.target.value)} placeholder="admin.example.com" borderRadius="12px" minH="72px" />
          </FormControl>
          <Textarea value={rateLimits} onChange={(event) => setRateLimits(event.target.value)} placeholder="Rate limits" borderRadius="12px" minH="56px" />
          <Textarea value={proofRules} onChange={(event) => setProofRules(event.target.value)} placeholder="Proof rules" borderRadius="12px" minH="56px" />
          <Textarea value={notes} onChange={(event) => setNotes(event.target.value)} placeholder="Program notes" borderRadius="12px" minH="56px" />
          <Button colorScheme="green" borderRadius="14px" isLoading={savingScope} onClick={handleScopeSave}>Save Scope</Button>
        </VStack>

        <VStack align="stretch" spacing={4}>
          <Box>
            <Heading size="sm" mb={3}>Proposed Actions</Heading>
            <VStack align="stretch" spacing={2} maxH="300px" overflowY="auto">
              {actions.length === 0 ? <Text fontSize="sm" color="gray.500">No pending actions.</Text> : actions.slice(0, 8).map((action) => (
                <ActionItem key={action.id} action={action} busy={busyAction} onApprove={handleApprove} onReject={handleReject} />
              ))}
            </VStack>
          </Box>
          <Divider />
          <Box>
            <Heading size="sm" mb={3}>Jobs</Heading>
            <VStack align="stretch" spacing={2} maxH="170px" overflowY="auto">
              {jobs.length === 0 ? <Text fontSize="sm" color="gray.500">No jobs queued.</Text> : jobs.slice(0, 6).map((job) => (
                <HStack key={job.id} justify="space-between" bg={softBg} borderRadius="12px" p={2}>
                  <Text fontSize="xs" fontFamily="mono" noOfLines={1}>{job.command}</Text>
                  <Badge colorScheme={statusScheme(job.status)}>{job.status}</Badge>
                </HStack>
              ))}
            </VStack>
          </Box>
          <Box>
            <Heading size="sm" mb={3}>Session Tools</Heading>
            <VStack align="stretch" spacing={2} maxH="120px" overflowY="auto">
              {toolInstalls.length === 0 ? <Text fontSize="sm" color="gray.500">No dynamic installs yet.</Text> : toolInstalls.slice(0, 5).map((install) => (
                <HStack key={install.id} justify="space-between" bg={softBg} borderRadius="12px" p={2}>
                  <Text fontSize="xs" fontWeight="700" noOfLines={1}>{install.tool_name}</Text>
                  <Badge colorScheme={statusScheme(install.status)}>{install.status}</Badge>
                </HStack>
              ))}
            </VStack>
          </Box>
          <Box>
            <Heading size="sm" mb={3}>Evidence</Heading>
            <VStack align="stretch" spacing={2} maxH="170px" overflowY="auto">
              {artifacts.length === 0 ? <Text fontSize="sm" color="gray.500">Evidence appears after runner jobs complete.</Text> : artifacts.slice(0, 5).map((artifact) => (
                <Box key={artifact.id} bg={softBg} borderRadius="12px" p={2}>
                  <Text fontSize="xs" fontWeight="700">{artifact.title}</Text>
                  <Text fontSize="xs" color="gray.500" noOfLines={3} whiteSpace="pre-wrap">{artifact.content}</Text>
                </Box>
              ))}
            </VStack>
          </Box>
        </VStack>
      </SimpleGrid>
    </Box>
  );
}
