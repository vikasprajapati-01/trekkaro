"use client";
import Image from "next/image";
import Link from "next/link";
import { Eye, EyeOff } from "lucide-react";
import { useState } from "react";

export function AccountForm({children, title, intro}:{
  children:React.ReactNode; title:string; intro?:string;
}) {
  return <main className="account-view">
    <div className="account-photo">
      <Image src="/roopkund.jpg" alt="Roopkund hiking path" fill sizes="(max-width: 760px) 1px, 44vw"/>
      <p>Roopkund trail · Uttarakhand</p>
    </div>
    <section>
      <p className="eyebrow">Trekkaro account</p>
      <h1>{title}</h1>
      {intro && <p className="muted mt-3">{intro}</p>}
      {children}
      {title !== "Login" && <Link href="/login" className="see-all mt-3">← Back to login</Link>}
    </section>
  </main>;
}

export function Password({id,label,value,onChange,login=false}:{
  id:string; label:string; value:string; onChange:(value:string)=>void; login?:boolean;
}) {
  const [visible,setVisible] = useState(false);
  return <div>
    <label htmlFor={id}>{label}</label>
    <div className="password">
      <input id={id} type={visible ? "text" : "password"} autoComplete={login ? "current-password" : "new-password"}
        minLength={login ? undefined : 8} required value={value} onChange={e=>onChange(e.target.value)}/>
      <button type="button" aria-label={`${visible ? "Hide" : "Show"} ${id === "confirm" ? "repeated password" : label.toLowerCase()}`}
        aria-controls={id} onClick={()=>setVisible(!visible)}>
        {visible ? <EyeOff size={19}/> : <Eye size={19}/>}
      </button>
    </div>
  </div>;
}
