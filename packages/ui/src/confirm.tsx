import React, {createContext, useCallback, useContext, useLayoutEffect, useRef, useState} from 'react';
import {Confirmation} from './components';

type Request = {
  owner: object;
  label: string;
  description: string;
  destructive: boolean;
  pillActions: boolean;
  resolve: (accepted: boolean) => void;
};
const ConfirmationContext = createContext<{
  open: (request: Request) => void;
  cancel: (owner: object) => void;
} | null>(null);

export function ConfirmationProvider({children}: {children: React.ReactNode}) {
  const pending = useRef<Request | null>(null);
  const [dialog, setDialog] = useState<Request | null>(null);
  const finish = useCallback((accepted: boolean) => {
    const request = pending.current;
    pending.current = null;
    setDialog(null);
    request?.resolve(accepted);
  }, []);
  const open = useCallback((request: Request) => {
    if (pending.current) {
      request.resolve(false);
      return;
    }
    pending.current = request;
    setDialog(request);
  }, []);
  const cancel = useCallback((owner: object) => {
    if (pending.current?.owner === owner) finish(false);
  }, [finish]);
  return <ConfirmationContext.Provider value={{open, cancel}}>
    {children}
    {dialog && <div data-brand="offlink"><Confirmation open title={dialog.label} description={dialog.description}
      affected={[]} confirmLabel={dialog.label} destructive={dialog.destructive} pillActions={dialog.pillActions}
      onCancel={() => finish(false)} onConfirm={() => finish(true)}/></div>}
  </ConfirmationContext.Provider>;
}

/** Closing the originating screen cancels its outstanding decision. */
export function useConfirmation() {
  const service = useContext(ConfirmationContext);
  if (!service) throw new Error('ConfirmationProvider is required');
  const {open, cancel} = service;
  const owner = useRef({});
  useLayoutEffect(() => () => cancel(owner.current), [cancel]);
  return useCallback((label: string, description: string, destructive = false, pillActions = false) =>
    new Promise<boolean>(resolve => open({owner: owner.current, label, description, destructive, pillActions, resolve})), [open]);
}
