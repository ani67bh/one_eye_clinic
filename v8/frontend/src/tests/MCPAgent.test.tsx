import { render, screen } from '@testing-library/react'
import { vi } from 'vitest'
import { MemoryRouter } from 'react-router-dom'
import MCPAgent from '../pages/MCPAgent'

vi.mock('../context/AuthContext', () => ({
  useAuth: () => ({ fullName: 'Test Staff', logout: vi.fn(), token: 'tok', role: 'staff' }),
}))

vi.mock('../services/api', () => ({
  default: { post: vi.fn().mockResolvedValue({ data: { reply: '', tool_calls: [] } }) },
}))

function renderAgent() {
  return render(<MemoryRouter><MCPAgent /></MemoryRouter>)
}

test('MCP Agent page renders chat header', () => {
  renderAgent()
  expect(screen.getByText(/One Eye Clinic — MCP Agent/i)).toBeInTheDocument()
})

test('MCP Agent page renders tool trace panel', () => {
  renderAgent()
  expect(screen.getByText(/MCP Tool Calls/i)).toBeInTheDocument()
})

test('MCP Agent page renders One Eye server label', () => {
  renderAgent()
  expect(screen.getAllByText(/One Eye/i).length).toBeGreaterThan(0)
})

test('MCP Agent page renders City Care Lab label', () => {
  renderAgent()
  expect(screen.getAllByText(/City Care Lab/i).length).toBeGreaterThan(0)
})

test('MCP Agent page renders input field', () => {
  renderAgent()
  expect(screen.getByPlaceholderText(/book, cancel, reschedule/i)).toBeInTheDocument()
})

test('MCP Agent page renders suggestion chips', () => {
  renderAgent()
  expect(screen.getByText(/Book Priya Sharma/i)).toBeInTheDocument()
})

test('MCP Agent page renders Back button', () => {
  renderAgent()
  expect(screen.getByText(/← Back/i)).toBeInTheDocument()
})
