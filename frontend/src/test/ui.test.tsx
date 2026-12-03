import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { vi } from 'vitest'
import { Confirm, Input, Load } from '../components/ui'
import { HBars, ShapBars } from '../components/charts'
import ProcessAnim, { ANIMATED } from '../process/ProcessAnim'
import { MemoryRouter } from 'react-router-dom'
import Result from '../components/Result'

it('confirm acts only on confirmation', async () => {
  const yes = vi.fn(), no = vi.fn(); render(<Confirm title="Delete order" text="Sure?" action="Delete order" onYes={yes} onNo={no} />)
  await userEvent.click(screen.getByText('Keep it')); expect(no).toHaveBeenCalled(); expect(yes).not.toHaveBeenCalled()
  await userEvent.keyboard('{Escape}'); expect(no).toHaveBeenCalledTimes(2)
  await userEvent.click(screen.getByRole('button', { name: 'Delete order' })); expect(yes).toHaveBeenCalled()
})
it('input links its error', () => { render(<Input label="Feed" error="Required." />); const i = screen.getByLabelText('Feed'); expect(i).toBeInvalid(); expect(i).toHaveAccessibleDescription('Required.') })
it('load shows errors with a working retry', async () => { const r = vi.fn(); render(<Load q={{ loading: false, error: 'Server down', data: null, reload: r }}>{() => null}</Load>); await userEvent.click(screen.getByText('Try again')); expect(r).toHaveBeenCalled() })
it('bars print their values', () => { render(<HBars label="b" rows={[{ label: 'Labour', value: 12.5 }, { label: 'Scrap', value: -3 }]} />); expect(screen.getByText('12.5')).toBeInTheDocument(); expect(screen.getByText('-3')).toBeInTheDocument() })
it('shap bars sign values', () => { render(<ShapBars base={1} prediction={2} unit="N" rows={[{ label: 'Feed', value: 1, shap: 1 }]} />); expect(screen.getByText('+1')).toBeInTheDocument() })
it('has twelve animations and each draws', () => { expect(ANIMATED).toHaveLength(12); ANIMATED.forEach(id => { const { container, unmount } = render(<ProcessAnim id={id} />); expect(container.querySelectorAll('svg *').length).toBeGreaterThan(10); unmount() }) })
const R = { process: 'milling', checks: [{ level: 'violation', message: 'Too fast' }], steps: [{ name: 'Milling', seconds: 60, formula: 'f' }], metrics: [], assumptions: ['A'], references: [], ml: [], currency: 'INR', process_seconds: 60, job: { batch_qty: 10 },
  cost: { per_component: 50, total: 500, per_operation: 50, batch_price: 600, selling_price: 60, profit_pct: 15, recovery_value: 0, notes: [], breakdown: [{ label: 'Raw material', amount: 500, share: 1 }] }, time: { per_component_s: 90, batch_completion_s: 900, throughput_per_h: 40, labour_s: 900, starts: 10, scrapped: 0, tool_changes: 0, parallel_s: 0, idle_machine_s: 0, machine_occupancy_s: 900, setup_s: 0, changeover_s: 0, loading_s: 0, processing_s: 600, unloading_s: 0, tool_change_s: 0, inspection_s: 0 }, energy: { batch_kwh: 2, is_measured: false, basis_label: 'Estimated from physics', active_kwh: 1, idle_kwh: 1, active_power_kw: 1, idle_power_kw: 1, per_component_kwh: .2, cost: 16, carbon_kg: 1, load_factor_actual: .2 } }
it('result states infeasibility, estimate basis and absence of a model', async () => {
  render(<MemoryRouter><Result r={R} /></MemoryRouter>); expect(screen.getByText('Not feasible as entered.')).toBeInTheDocument(); expect(screen.getByText('estimated')).toBeInTheDocument()
  await userEvent.click(screen.getByRole('tab', { name: 'Model cross-check' })); expect(screen.getByText(/No trained model applies/)).toBeInTheDocument()
})
