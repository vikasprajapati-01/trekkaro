"use client";
import { useEffect, useRef } from "react";

export default function ConfirmDialog({title, busy, onClose, children}:{
  title:string; busy:boolean; onClose:()=>void; children:React.ReactNode;
}) {
  const ref=useRef<HTMLDialogElement>(null);
  useEffect(()=>{
    const dialog=ref.current!;
    dialog.showModal();
    dialog.querySelector<HTMLElement>("[data-initial-focus]")?.focus();
    return ()=>dialog.close();
  },[]);
  return <dialog ref={ref} className="confirm" aria-labelledby="confirm-title"
    onCancel={event=>{event.preventDefault(); if(!busy) onClose();}}>
    <h2 id="confirm-title" className="mb-4">{title}</h2>
    <div className="grid gap-4">{children}</div>
  </dialog>;
}
