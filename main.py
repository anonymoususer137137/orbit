<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no">
<meta name="theme-color" content="#0a0506">
<title>SOLANA — Arcade</title>
<script src="https://telegram.org/js/telegram-web-app.js"></script>
<style>
:root{
    --bg:#0a0506;
    --panel:#14090b;
    --panel2:#1f0d12;
    --line:#3a1215;
    --muted:#a6887c;
    --text:#fdf0d5;
    --gold:#d4af37;
    --gold-light:#f5d77b;
    --gold-dark:#8a5a19;
    --burgundy:#4a1010;
    --green:#68e0ad;
    --red:#ff7185;
}
*{box-sizing:border-box}
body{margin:0;background:radial-gradient(ellipse at 50% -20%,#2b0d12 0%,var(--bg) 48%);color:var(--text);font:clamp(13px, 3vw, 15px) Inter,system-ui,-apple-system,Segoe UI,sans-serif;min-height:100vh;overflow-x:hidden}
button{font:inherit;border:0;cursor:pointer;color:inherit}

.app{max-width:520px;margin:auto;padding:clamp(12px, 4vw, 20px);position:relative;z-index:1}

/* Водяной знак на фоне */
.app::before {
    content: "";
    position: fixed;
    top: 50%; left: 50%;
    width: clamp(300px, 80vw, 600px); 
    height: clamp(300px, 80vw, 600px);
    transform: translate(-50%, -50%);
    background-image: url("data:image/svg+xml,%3Csvg viewBox='0 0 24 24' xmlns='http://www.w3.org/2000/svg'%3E%3Cpath fill='%23d4af37' fill-opacity='0.03' d='M12 2C11.5 2 11 2.5 11 3V4.5C9.5 5 8 7 8 9C8 10.5 9 11.5 9 12C9 12.5 8.5 13 7 13C4 13 2 10 2 10C2 10 3 14 6 15.5C6.5 15.8 7 16 7 16.5C7 17 6 18 6 18C6 18 7.5 18.5 9 18C9.5 17.8 10 17.5 11 18V22H13V18C14 17.5 14.5 17.8 15 18C16.5 18.5 18 18 18 18C18 18 17 17 17 16.5C17 16 17.5 15.8 18 15.5C21 14 22 10 22 10C22 10 20 13 17 13C15.5 13 15 12.5 15 12C15 11.5 16 10.5 16 9C16 7 14.5 5 13 4.5V3C13 2.5 12.5 2 12 2Z'/%3E%3C/svg%3E");
    background-repeat: no-repeat;
    background-position: center;
    background-size: contain;
    pointer-events: none;
    z-index: -1;
}

.top{display:flex;align-items:center;justify-content:space-between;margin:0 2px clamp(12px, 3vw, 24px)}
.brand{font-weight:900;letter-spacing:clamp(2px, 1vw, 4px);font-size:clamp(16px, 5vw, 21px);color:var(--gold); display:flex; align-items:center; gap:clamp(4px, 1vw, 6px); text-shadow: 0 0 10px rgba(212,175,55,0.3);}
.brand span{color:var(--text)}
.avatar{width:clamp(30px, 8vw, 38px);height:clamp(30px, 8vw, 38px);border-radius:clamp(8px, 2vw, 13px);background:var(--panel2);display:grid;place-items:center;color:var(--gold);font-weight:800;border:1px solid var(--gold-dark);font-size:clamp(12px, 3vw, 14px); box-shadow: 0 0 10px rgba(212,175,55,0.1);}

.balance{background:linear-gradient(135deg,#2b0d12,#14090b 72%);border:1px solid var(--gold-dark);border-radius:clamp(14px, 4vw, 22px);padding:clamp(12px, 3vw, 20px);margin-bottom:clamp(12px, 3vw, 16px);box-shadow:0 8px 24px rgba(0,0,0,0.8), inset 0 0 20px rgba(212,175,55,0.05); position: relative; overflow: hidden;}
.balance::after { content: "⚜"; position: absolute; right: -5px; bottom: -15px; font-size: clamp(60px, 20vw, 100px); color: rgba(212,175,55,0.05); pointer-events: none; z-index: 0;}
.balance > * { position: relative; z-index: 1; }
.eyebrow{font-size:clamp(9px, 2.5vw, 11px);color:var(--muted);letter-spacing:1.2px;text-transform:uppercase}
.amount{display:flex;align-items:baseline;gap:clamp(4px, 1.5vw, 7px);font-size:clamp(24px, 8vw, 34px);font-weight:800;letter-spacing:-0.5px;margin:clamp(4px, 1.5vw, 8px) 0 clamp(10px, 3vw, 16px);white-space:nowrap;}
.amount .sola-label { font-size:clamp(10px, 3vw, 13px); color: var(--muted); font-weight: normal; }
.coin{color:var(--gold);font-size:clamp(18px, 5vw, 24px); display:flex; align-items:center; filter: drop-shadow(0 0 5px rgba(212,175,55,0.5));}
.actions{display:grid;grid-template-columns:1fr 1fr;gap:clamp(6px, 2vw, 10px)}
.action{padding:clamp(8px, 2.5vw, 12px);border-radius:clamp(8px, 2vw, 12px);background:var(--panel2);color:var(--gold);font-weight:600;border:1px solid var(--gold-dark); transition: 0.2s;font-size:clamp(11px, 3.5vw, 14px); display:flex; justify-content:center; align-items:center; gap:4px;}
.action:hover { box-shadow: 0 0 10px rgba(212,175,55,0.2); }
.action:active{transform: scale(0.98);}
.action:disabled{opacity:.6;cursor:not-allowed}
.action.secondary{background:var(--panel);color:var(--muted);border-color:var(--line)}

/* Переключатель игр */
.game-switcher{display:flex; gap:clamp(4px, 1.5vw, 8px); margin-bottom:clamp(12px, 3vw, 16px); background:var(--panel); padding:clamp(3px, 1vw, 6px); border-radius:clamp(10px, 3vw, 16px); border:1px solid var(--line); box-shadow: inset 0 0 10px rgba(0,0,0,0.5);}
.game-tab{flex:1; padding:clamp(6px, 2vw, 10px); border-radius:clamp(6px, 2vw, 10px); font-weight:700; font-size:clamp(12px, 3.5vw, 14px); color:var(--muted); background:transparent; transition:0.3s; border: 1px solid transparent; white-space:nowrap;}
.game-tab.active{background:var(--gold-dark); color:var(--text); border-color: var(--gold); box-shadow: 0 0 10px rgba(212,175,55,0.3);}

/* Свайп контейнер */
.games-container{overflow:hidden; width:100%; position:relative;}
.games-track{display:flex; width:300%; transition:transform 0.3s ease;}
.game-screen{width:33.333%; flex-shrink:0; padding:0 4px;}

.section-head{display:flex;justify-content:space-between;align-items:center;margin:4px 2px clamp(8px, 2vw, 12px)}
.section-head h2{font-size:clamp(14px, 4vw, 17px);margin:0;color:var(--gold); display:flex; align-items:center; gap:4px;}
.tag{font-size:clamp(9px, 2.5vw, 11px);color:var(--gold-light);background:rgba(212,175,55,0.1);padding:clamp(3px, 1vw, 6px) clamp(6px, 2vw, 9px);border-radius:10px;border:1px solid var(--gold-dark)}
.game{background:var(--panel);border:1px solid var(--line);border-radius:clamp(14px, 4vw, 22px);padding:clamp(8px, 2.5vw, 14px); box-shadow: inset 0 0 30px rgba(0,0,0,0.6);}

/* Арена с ракеткой */
.arena{height:clamp(150px, 45vw, 210px);border-radius:clamp(10px, 3vw, 16px);background-color:#050203;background-image:radial-gradient(ellipse at 50% 100%,#2b0d12,#050203 68%);position:relative;overflow:hidden;border:1px solid var(--line); box-shadow: inset 0 0 20px rgba(212,175,55,0.05);}
.stars-bg { position: absolute; inset: 0; width: 100%; height: 100%; overflow: hidden; opacity: 0.4; transition: opacity 0.5s; }
.stars-bg.active { opacity: 1; }
.star-dot { position: absolute; background: var(--gold-light); border-radius: 50%; opacity: 0.3; box-shadow: 0 0 4px var(--gold); }
@keyframes fly-left { 0% { transform: translateX(0); } 100% { transform: translateX(-150vw); } }

/* ЕДИНЫЙ SVG ДЛЯ ЛИНИИ И РАКЕТЫ */
.flight-svg { position: absolute; inset: 0; width: 100%; height: 100%; pointer-events: none; z-index: 2; overflow: visible;}
.flight-svg .path-line { fill: none; stroke: var(--gold); stroke-width: 2; stroke-dasharray: 4 6; filter: drop-shadow(0 0 6px var(--gold)); opacity: 0.8; }

.explosion { position: absolute; font-size: clamp(40px, 10vw, 60px); opacity: 0; transition: opacity 0.2s, transform 0.2s; z-index: 4; transform: translate(-50%, -50%) scale(0.5); pointer-events: none; display:flex; align-items:center; justify-content:center;}
.explosion.active { opacity: 1; transform: translate(-50%, -50%) scale(1.5); filter: drop-shadow(0 0 15px rgba(212,175,55,0.8));}

.mult{position:absolute; top:50%; left:50%; transform:translate(-50%, -50%); font-size:clamp(28px, 9vw, 42px); font-weight:850; letter-spacing:-1px; color: var(--text); text-shadow:0 0 20px rgba(212,175,55,0.4); z-index: 10; text-align: center;}
.mult.crashed{color:var(--red); text-shadow:0 0 20px rgba(255,113,133,0.4)}
.mult.cashed{color:var(--green); text-shadow:0 0 20px rgba(104,224,173,0.4)}
.mult small{display:block; text-align:center; font-size:clamp(8px, 2.5vw, 10px); letter-spacing:1px; color:var(--muted); margin-top:2px; font-weight: normal;}

/* БОКСЫ SOLANA STYLE */
.boxes-grid{display:grid; grid-template-columns:repeat(3, 1fr); gap:clamp(6px, 2vw, 10px); align-items:end;}
.box-card{background:linear-gradient(180deg, #2b0d12 0%, #14090b 100%); border:1px solid var(--line); border-radius:clamp(10px, 3vw, 16px); padding:clamp(10px, 3vw, 15px) clamp(4px, 1.5vw, 10px); text-align:center; position:relative; overflow:hidden; cursor:pointer; transition:transform 0.2s; display:flex; flex-direction:column; justify-content:flex-end; box-shadow: inset 0 0 20px rgba(0,0,0,0.5);}
.box-card:hover { box-shadow: inset 0 0 20px rgba(212,175,55,0.1), 0 0 10px rgba(212,175,55,0.1); border-color: var(--gold-dark); }
.box-card:active{transform:scale(0.95);}
.box-card::before{content:""; position:absolute; top:0; left:0; right:0; height:40%; background:linear-gradient(180deg, rgba(212,175,55,0.05) 0%, transparent 100%); pointer-events:none;}

.box-svg { width: 100%; max-width: clamp(50px, 15vw, 80px); margin: 0 auto clamp(6px, 2vw, 10px); filter: drop-shadow(0 6px 10px rgba(0,0,0,0.8)); transition: transform 0.2s; }
.box-common { transform: scale(1); }
.box-rare { transform: scale(1.15); border-color: var(--gold-dark); background:linear-gradient(180deg, #3a1215 0%, #14090b 100%); }
.box-epic { transform: scale(1.3); border-color: var(--gold); background:linear-gradient(180deg, #4a1010 0%, #14090b 100%); box-shadow: 0 0 15px rgba(212,175,55,0.15); }
.box-reward{font-size:clamp(10px, 3vw, 12px); color:var(--gold-light); font-weight:700; margin-bottom:2px;}
.box-cost{font-size:clamp(9px, 2.5vw, 11px); color:var(--text); background:#050203; padding:clamp(3px, 1vw, 4px) clamp(6px, 2vw, 8px); border-radius:6px; display:flex; align-items:center; justify-content:center; gap:2px; border:1px solid var(--line);}

/* ИГРА МИНЫ */
.mines-grid { display: grid; grid-template-columns: repeat(5, 1fr); gap: clamp(4px, 1.5vw, 8px); margin: 0 auto; width: 100%; max-width: 320px; }
.mines-cell { 
    aspect-ratio: 1; 
    background: radial-gradient(circle at 30% 30%, #4a2c11 0%, #2b1608 100%); 
    border-radius: 8px; 
    box-shadow: inset 0 -4px 0 #1a0d05, 0 4px 6px rgba(0,0,0,0.4); 
    cursor: pointer; 
    position: relative; 
    overflow: hidden; 
    transition: transform 0.1s;
    border: 1px solid #5a3410;
}
.mines-cell:active { transform: scale(0.95); }
.mines-cell::before { content: ""; position: absolute; top: 0; left: 0; width: 100%; height: 100%; background-image: radial-gradient(#6b4018 1px, transparent 1px); background-size: 6px 6px; opacity: 0.3; pointer-events: none; }
.mines-cell.revealed { background: #0a0506; box-shadow: inset 0 4px 8px rgba(0,0,0,0.8); border-color: #1f0d12; cursor: default; }
.mines-cell.revealed::after { content: ""; position: absolute; top: 50%; left: 50%; transform: translate(-50%, -50%); width: 40%; height: 40%; background: radial-gradient(circle, #d4af37 0%, #8a5a19 100%); border-radius: 50%; box-shadow: 0 0 10px #d4af37; }
.mines-cell.mine { background: #ff7185; animation: shake 0.4s; box-shadow: 0 0 20px #ff7185; }
.mines-cell.mine::after { content: "💥"; position: absolute; top: 50%; left: 50%; transform: translate(-50%, -50%); font-size: 24px; }

/* РУЛЕТКА */
.roulette-container{width:100%; height:clamp(80px, 25vw, 100px); background:#050203; border-radius:clamp(10px, 3vw, 16px); border:1px solid var(--line); position:relative; overflow:hidden; margin-bottom:10px; box-shadow: inset 0 0 15px rgba(0,0,0,0.8);}
.roulette-track{display:flex; position:absolute; left:0; top:0; height:100%; align-items:center;}
.roulette-item{width:clamp(60px, 18vw, 80px); height:clamp(60px, 18vw, 80px); flex-shrink:0; display:flex; flex-direction:column; align-items:center; justify-content:center; border-right:1px solid var(--line); font-weight:800; font-size:clamp(12px, 3.5vw, 14px); color:var(--text);}
.roulette-pointer{position:absolute; left:50%; top:0; bottom:0; width:2px; background:var(--gold); transform:translateX(-50%); z-index:10; box-shadow:0 0 10px var(--gold);}
.roulette-pointer::before, .roulette-pointer::after {content:""; position:absolute; left:50%; transform:translateX(-50%); border-left:5px solid transparent; border-right:5px solid transparent;}
.roulette-pointer::before{top:-2px; border-top:6px solid var(--gold);}
.roulette-pointer::after{bottom:-2px; border-bottom:6px solid var(--gold);}

.controls{padding-top:clamp(8px, 2.5vw, 14px)}
.labelrow{display:flex;justify-content:space-between;align-items:center;color:var(--muted);font-size:clamp(10px, 3vw, 12px);margin-bottom:clamp(4px, 1.5vw, 8px)}
.betrow{display:flex;gap:clamp(4px, 1.5vw, 8px)}
.betrow input{min-width:0;flex:1;background:#050203;border:1px solid var(--line);border-radius:clamp(8px, 2vw, 12px);color:var(--text);padding:clamp(8px, 2.5vw, 13px);font-size:clamp(14px, 4vw, 16px);outline:none;transition: 0.2s;}
.betrow input:focus{border-color:var(--gold); box-shadow: 0 0 10px rgba(212,175,55,0.2);}
.betrow input:disabled{opacity:0.5;cursor:not-allowed}
.step{width:clamp(32px, 9vw, 44px);border-radius:clamp(8px, 2vw, 12px);background:var(--panel2);font-weight:700;color:var(--gold);border:1px solid var(--line);font-size:clamp(14px, 4vw, 16px); display:flex; align-items:center; justify-content:center;}
.play{width:100%;padding:clamp(10px, 3.5vw, 15px);border-radius:clamp(10px, 3vw, 13px);margin-top:clamp(8px, 2.5vw, 10px);background:linear-gradient(135deg,var(--gold-light),var(--gold));color:#14090b;font-weight:800;box-shadow:0 6px 20px rgba(212,175,55,0.2);transition:transform .1s;font-size:clamp(14px, 4vw, 16px); text-shadow: 0 1px 0 rgba(255,255,255,0.2);}
.play:hover { box-shadow:0 6px 25px rgba(212,175,55,0.4); }
.play:active{transform:scale(.98)}
.play:disabled{opacity:.45;cursor:not-allowed; box-shadow: none;}
.play.cashout{background:linear-gradient(135deg,#4adf9f,#2fb87a);color:#062b18;box-shadow:0 6px 20px rgba(104,224,173,0.3)}
.hint{text-align:center;color:var(--muted);font-size:clamp(9px, 2.5vw, 11px);margin:8px 0 0;line-height:1.4}
.countdown{font-size:clamp(10px, 3vw, 12px);color:var(--gold-light);text-align:center;margin:0 0 clamp(6px, 2vw, 10px);letter-spacing:.5px;min-height:14px}

.tabs{display:grid;grid-template-columns:repeat(3,1fr);gap:clamp(4px, 1.5vw, 8px);margin-top:clamp(12px, 3vw, 18px)}
.tab{background:var(--panel);border:1px solid var(--line);padding:clamp(8px, 2.5vw, 12px) clamp(2px, 1vw, 6px);border-radius:clamp(8px, 2.5vw, 13px);color:var(--muted);font-size:clamp(11px, 3vw, 13px);transition: 0.2s;}
.tab.active{color:var(--gold);border-color:var(--gold-dark);background:rgba(212,175,55,0.1); box-shadow: 0 0 10px rgba(212,175,55,0.1);}
.panel{margin-top:clamp(10px, 2.5vw, 12px);background:var(--panel);border:1px solid var(--line);border-radius:clamp(10px, 3vw, 17px);padding:clamp(10px, 3vw, 15px);min-height:80px; box-shadow: inset 0 0 20px rgba(0,0,0,0.5);}
.panel h3{font-size:clamp(12px, 3.5vw, 14px);margin:0 0 6px;color:var(--gold)}
.muted{color:var(--muted);font-size:clamp(10px, 2.5vw, 12px);line-height:1.4}
.history-item{display:flex;justify-content:space-between;padding:clamp(4px, 1.5vw, 9px) 0;border-bottom:1px solid var(--line);font-size:clamp(10px, 3vw, 12px)}
.history-item:last-child{border:0}
.positive{color:var(--green)}
.negative{color:var(--red)}
.footer{text-align:center;color:var(--muted);font-size:clamp(8px, 2vw, 10px);margin-top:16px}

.history-strip{display:flex;gap:clamp(3px, 1vw, 6px);overflow-x:auto;padding:4px 0;margin-bottom:8px;white-space:nowrap;scrollbar-width:none}
.history-strip::-webkit-scrollbar{display:none}
.history-badge{padding:clamp(2px, 0.5vw, 4px) clamp(4px, 1.5vw, 8px);border-radius:6px;font-size:clamp(9px, 2.5vw, 11px);font-weight:700;background:rgba(255,113,133,0.1);color:var(--red);border:1px solid rgba(255,113,133,0.3)}
.history-badge.high{background:rgba(255,113,133,0.15);border-color:var(--red)}
.history-badge.win{background:rgba(104,224,173,0.1);color:var(--green);border-color:rgba(104,224,173,0.3)}
.history-badge.crashed{background:rgba(255,113,133,0.1);color:var(--red);border-color:rgba(255,113,133,0.3)}

.live-feed{display:flex;flex-direction:column;gap:clamp(2px, 1vw, 4px);margin:10px 0 0;max-height:clamp(140px, 40vw, 180px);overflow-y:auto;padding-right:4px}
.live-feed::-webkit-scrollbar{width:3px}
.live-feed::-webkit-scrollbar-thumb{background:var(--line);border-radius:3px}
.feed-item{display:flex;justify-content:space-between;align-items:center;padding:clamp(4px, 1.5vw, 6px) clamp(6px, 2vw, 10px);background:var(--panel2);border-radius:6px;font-size:clamp(9px, 2.5vw, 11px);transition: background 0.3s, color 0.3s;border-left:2px solid transparent;}
.feed-item.win{border-left-color:var(--green);background:rgba(104,224,173,0.05);color:var(--green)}
.feed-item.loss{border-left-color:var(--red);background:rgba(255,113,133,0.05);color:var(--red)}
.feed-item.flying{border-left-color:var(--gold);color:var(--gold)}
.feed-user{font-weight:600;max-width:clamp(60px, 20vw, 100px);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--text)}
.feed-bet{font-size:clamp(8px, 2vw, 10px);color:var(--muted); display:flex; align-items:center; gap:2px;}
.feed-mult{font-weight:700}

.modal{position:fixed;inset:0;background:rgba(5,2,3,.85);display:none;align-items:center;justify-content:center;z-index:100;padding:12px;backdrop-filter:blur(8px)}
.modal.open{display:flex}
.modal-content{background:linear-gradient(180deg,#1f0d12 0%,#0a0506 100%);border-radius:clamp(14px, 4vw, 20px);border:1px solid var(--gold-dark);padding:clamp(14px, 4vw, 22px);width:100%;max-width:clamp(300px, 90vw, 420px);max-height:85vh;overflow-y:auto;position:relative;box-shadow: 0 20px 40px rgba(0,0,0,0.9);}
.modal-close{position:absolute;top:8px;right:12px;font-size:24px;background:none;color:var(--muted);line-height:1}
.modal-content h2{margin:0 0 4px;font-size:clamp(16px, 4.5vw, 19px);color:var(--gold); text-shadow: 0 0 10px rgba(212,175,55,0.3);}
.modal-sub{color:var(--muted);font-size:clamp(10px, 2.5vw, 12px);margin-bottom:12px}

.dep-tabs{display:flex;gap:clamp(4px, 1.5vw, 8px);margin-bottom:12px}
.dep-tab{flex:1;padding:clamp(8px, 2.5vw, 11px);border-radius:clamp(6px, 2vw, 11px);background:var(--panel2);font-size:clamp(11px, 3vw, 13px);font-weight:600;color:var(--muted);border:1px solid transparent; display:flex; justify-content:center; align-items:center; gap:4px;}
.dep-tab.active{background:rgba(212,175,55,0.1);color:var(--gold);border-color:var(--gold-dark)}
.dep-input{width:100%;padding:clamp(10px, 3vw, 14px);border-radius:clamp(8px, 2vw, 12px);background:#050203;border:1px solid var(--line);color:var(--text);font-size:clamp(14px, 4vw, 16px);margin-bottom:8px;outline:none}
.dep-input:focus{border-color:var(--gold); box-shadow: 0 0 10px rgba(212,175,55,0.2);}
.dep-quick{display:grid;grid-template-columns:repeat(4,1fr);gap:4px;margin-bottom:10px}
.dep-quick button{padding:clamp(6px, 2vw, 9px) 2px;border-radius:clamp(6px, 2vw, 10px);background:var(--panel2);font-size:clamp(10px, 2.5vw, 12px);color:var(--muted);border:1px solid var(--line);}
.dep-quick button.active{background:var(--gold);color:#14090b;border-color:var(--gold);}
.dep-btn{width:100%;padding:clamp(10px, 3.5vw, 15px);border-radius:clamp(10px, 3vw, 13px);background:linear-gradient(135deg,var(--gold-light),var(--gold));color:#14090b;font-weight:800;font-size:clamp(13px, 4vw, 15px);box-shadow:0 4px 15px rgba(212,175,55,0.2); display:flex; justify-content:center; align-items:center; gap:4px;}
.dep-btn:disabled{opacity:.5;cursor:not-allowed}
.dep-rate{background:var(--panel2);border-radius:8px;padding:clamp(8px, 2vw, 11px) clamp(8px, 2.5vw, 13px);font-size:clamp(10px, 2.5vw, 12px);color:var(--muted);display:flex;justify-content:space-between;margin-bottom:10px;border:1px solid var(--line);}
.dep-rate b{color:var(--gold-light)}
.dep-hint{font-size:clamp(9px, 2.5vw, 11px);color:var(--muted);margin-top:10px;text-align:center;line-height:1.3}

@keyframes shake{0%{transform:translate(1px,1px) rotate(0deg)}10%{transform:translate(-1px,-2px) rotate(-1deg)}20%{transform:translate(-3px,0px) rotate(1deg)}30%{transform:translate(3px,2px) rotate(0deg)}40%{transform:translate(1px,-1px) rotate(1deg)}50%{transform:translate(-1px,2px) rotate(-1deg)}60%{transform:translate(-3px,1px) rotate(0deg)}70%{transform:translate(2px,1px) rotate(-1deg)}80%{transform:translate(-1px,-1px) rotate(1deg)}90%{transform:translate(2px,2px) rotate(0deg)}100%{transform:translate(1px,-2px) rotate(-1deg)}}
.shake{animation:shake .4s}

.switch{position:relative;display:inline-block;width:clamp(28px, 8vw, 36px);height:clamp(16px, 4vw, 20px);margin-left:4px}
.switch input{opacity:0;width:0;height:0}
.slider{position:absolute;cursor:pointer;top:0;left:0;right:0;bottom:0;background-color:var(--panel2);transition:.4s;border-radius:20px;border:1px solid var(--line);}
.slider:before{position:absolute;content:"";height:clamp(10px, 3vw, 14px);width:clamp(10px, 3vw, 14px);left:2px;bottom:2px;background-color:var(--muted);transition:.4s;border-radius:50%}
input:checked+.slider{background-color:var(--gold-dark);border-color:var(--gold)}
input:checked+.slider:before{transform:translateX(clamp(10px, 3vw, 16px));background-color:var(--gold-light)}

@media(min-height:800px){.app{padding-top:16px}.arena{height:220px}}
</style>
</head>
<body>

<div class="app">
 <header class="top"><div class="brand">SOL<span>ANA</span></div><div class="avatar" id="avatar">S</div></header>
 <section class="balance">
  <div class="eyebrow">ТВОЙ БАЛАНС</div>
  <div class="amount"><span class="coin">⚜</span><span id="balance">1 000</span> <span class="sola-label">SOLA</span></div>
  <div class="actions"><button class="action" id="depositBtn">＋ Пополнить</button><button class="action secondary" id="withdrawBtn">↗ Вывести</button></div>
 </section>

 <div class="game-switcher">
     <button class="game-tab active" id="tab-rocket">Ракетка</button>
     <button class="game-tab" id="tab-boxes">Боксы</button>
     <button class="game-tab" id="tab-mines">Мины</button>
 </div>

 <div class="games-container">
     <div class="games-track" id="gamesTrack">
         
         <!-- РАКЕТКА -->
         <div class="game-screen">
             <div class="section-head"><h2>Космос</h2><span class="tag">DEMO</span></div>
             <section class="game">
              <div class="history-strip" id="historyStrip"></div>
              
              <div class="arena" id="arena">
                <div class="stars-bg" id="starsBg"></div>
                <svg class="flight-svg" id="flightSvg" viewBox="0 0 400 210" preserveAspectRatio="none">
                    <defs>
                        <linearGradient id="minimalGold" x1="0%" y1="0%" x2="100%" y2="100%">
                            <stop offset="0%" stop-color="#F5D77B" />
                            <stop offset="100%" stop-color="#D9A441" />
                        </linearGradient>
                    </defs>
                    <path id="flightPathLine" class="path-line" d="M 30 180" />
                    <g id="rocketGroup" transform="translate(30, 180)">
                        <path d="M 15 0 L -10 -10 L -4 0 L -10 10 Z" fill="url(#minimalGold)" stroke="#FFF" stroke-width="1.5" stroke-linejoin="round" filter="drop-shadow(0 4px 6px rgba(0,0,0,0.5))"/>
                    </g>
                </svg>
                <div class="explosion" id="explosion">💥</div>
                <div class="mult" id="mult">1.00x<small id="status">ЗАГРУЗКА...</small></div>
              </div>
              
              <div class="controls">
               <div class="countdown" id="countdown"></div>
               <div class="labelrow"><span>СТАВКА</span><span>МИНИМУМ 10 ⚜</span></div>
               <div class="betrow"><input id="bet" type="number" min="10" step="10" value="50" inputmode="numeric"><button class="step" id="minus">−</button><button class="step" id="plus">+</button></div>
               
               <div class="labelrow" style="margin-top:13px">
                 <span style="display:flex;align-items:center">АВТОВЫВОД
                   <label class="switch"><input type="checkbox" id="autoToggle" checked><span class="slider"></span></label>
                 </span>
                 <span>КОЭФФИЦИЕНТ</span>
               </div>
               <div class="betrow" id="autoInputRow"><input id="autoTarget" type="number" min="1.01" step="0.01" value="2.00" inputmode="decimal"><span style="align-self:center;color:var(--muted);font-size:12px;padding-right:8px">x</span></div>
               
               <button class="play" id="play">СТАВКА</button>
              </div>
             </section>
         </div>

         <!-- БОКСЫ -->
         <div class="game-screen">
             <div class="section-head"><h2>Боксы</h2><button class="tag" id="showChancesBtn" style="border:0; cursor:pointer;">ШАНСЫ</button></div>
             <section class="game" style="min-height:260px;">
                 <div class="boxes-grid" id="boxesGrid"></div>
             </section>
         </div>

         <!-- МИНЫ -->
         <div class="game-screen">
             <div class="section-head"><h2>Мины</h2><span class="tag" id="minesStatusTag">ЖДЕТ</span></div>
             <section class="game" style="min-height:260px;">
                 <div id="minesSetup" style="text-align:center; padding: 10px;">
                     <div class="labelrow" style="justify-content:center; gap:10px; margin-bottom:15px;">
                         <span>МИН:</span>
                         <select id="minesCount" style="background:#050203; color:white; border:1px solid var(--line); padding:5px; border-radius:6px;">
                             <option value="1">1</option>
                             <option value="3" selected>3</option>
                             <option value="5">5</option>
                             <option value="10">10</option>
                         </select>
                     </div>
                     <div class="labelrow" style="justify-content:center; margin-bottom:10px;">СТАВКА</div>
                     <div class="betrow" style="max-width: 200px; margin: 0 auto;">
                         <input id="minesBet" type="number" min="10" step="10" value="50" inputmode="numeric">
                         <button class="step" id="minesMinus">−</button>
                         <button class="step" id="minesPlus">+</button>
                     </div>
                     <button class="play" id="minesStartBtn" style="margin-top:20px;">НАЧАТЬ</button>
                 </div>
                 <div id="minesGame" style="display:none;">
                     <div class="mines-grid" id="minesGrid"></div>
                     <div style="text-align:center; margin-top:15px;">
                         <h3 style="color:var(--gold); font-size:24px; margin:0;" id="minesMult">1.00x</h3>
                         <p class="muted" id="minesResultText" style="min-height:16px;"></p>
                     </div>
                     <button class="play cashout" id="minesCashoutBtn" disabled>ЗАБРАТЬ 0 ⚜</button>
                 </div>
             </section>
         </div>

     </div>
 </div>
 
 <div class="live-feed" id="liveFeed"></div>
 
 <nav class="tabs"><button class="tab active" data-tab="game">Игра</button><button class="tab" data-tab="history">История</button><button class="tab" data-tab="profile">Профиль</button></nav>
 <section class="panel" id="panel"><h3>Как играть</h3><div class="muted">Выбери игру и сделай ставку.</div></section>
 <div class="footer">SOLANA ARCADE · ВИРТУАЛЬНЫЕ МОНЕТЫ</div>
</div>

<div class="modal" id="rouletteModal">
    <div class="modal-content" style="text-align:center; padding-top:20px;">
        <h2 id="rouletteTitle">Открытие бокса</h2>
        <div class="roulette-container" style="margin-top:12px;">
            <div class="roulette-pointer"></div>
            <div class="roulette-track" id="rouletteTrack"></div>
        </div>
        <h1 id="rouletteResult" style="font-size:26px; margin:0 0 6px; color:var(--green); opacity:0; transition:opacity 0.5s;">0 ⚜</h1>
        <button class="dep-btn" id="spinBtn" style="margin-top:6px;">Открыть за 100 ⚜</button>
        <button class="dep-btn" id="closeRouletteBtn" style="margin-top:6px; background:var(--panel2); color:var(--gold); border:1px solid var(--gold-dark); display:none;">Забрать</button>
    </div>
</div>

<div class="modal" id="chancesModal">
  <div class="modal-content">
    <button class="modal-close" id="chancesClose">×</button>
    <h2>Шансы</h2>
    <div class="dep-tabs" id="chancesTabs" style="margin-top:8px;">
        <button class="dep-tab active" data-cbox="1">Бокс 1</button>
        <button class="dep-tab" data-cbox="2">Бокс 2</button>
        <button class="dep-tab" data-cbox="3">Бокс 3</button>
    </div>
    <div id="chancesList" style="display:flex; flex-direction:column; gap:4px;"></div>
  </div>
</div>

<div class="modal" id="depositModal">
  <div class="modal-content">
    <button class="modal-close" id="depositClose">×</button>
    <h2>Пополнение</h2>
    <div class="dep-tabs" style="margin-top:8px;">
      <button class="dep-tab active" data-deptab="stars">⭐ Звёзды</button>
      <button class="dep-tab" data-deptab="crypto">₿ Крипта</button>
    </div>
    <div id="starsPanel">
      <div class="dep-rate"><span>Курс</span><b id="starsRate">1 ⭐ = 6 ⚜</b></div>
      <input class="dep-input" id="starsAmount" type="number" min="1" step="1" value="50" inputmode="numeric" placeholder="Кол-во звёзд">
      <div class="dep-quick" data-target="stars">
        <button data-val="25">25</button><button data-val="50">50</button><button data-val="100">100</button><button data-val="250">250</button>
      </div>
      <div class="dep-rate"><span>Получишь</span><b id="starsCredit">300 ⚜</b></div>
      <button class="dep-btn" id="buyStars">Оплатить звёздами</button>
    </div>
    <div id="cryptoPanel" style="display:none">
      <div class="dep-tabs" id="assetTabs" style="margin-bottom:8px">
        <button class="dep-tab active" data-asset="TON">TON</button>
        <button class="dep-tab" data-asset="USDT">USDT</button>
        <button class="dep-tab" data-asset="TRX">TRX</button>
      </div>
      <div class="dep-rate"><span>Курс</span><b id="cryptoRate">1 TON = 2200 ⚜</b></div>
      <input class="dep-input" id="cryptoAmount" type="number" min="0" step="0.01" value="1" inputmode="decimal" placeholder="Сумма">
      <div class="dep-rate"><span>Получишь</span><b id="cryptoCredit">2 200 ⚜</b></div>
      <button class="dep-btn" id="buyCrypto">Оплатить криптой</button>
    </div>
  </div>
</div>

<div class="modal" id="withdrawModal">
  <div class="modal-content">
    <button class="modal-close" id="withdrawClose">×</button>
    <h2>Вывод</h2>
    <div class="dep-tabs" id="wdAssetTabs" style="margin-top:8px;">
      <button class="dep-tab active" data-wdasset="TON">TON</button>
      <button class="dep-tab" data-wdasset="USDT">USDT</button>
      <button class="dep-tab" data-wdasset="TRX">TRX</button>
    </div>
    <div class="labelrow" style="margin-top:8px;"><span>СУММА (SOLA)</span><span id="wdRateLabel">1 TON = 2200 ⚜</span></div>
    <input class="dep-input" id="wdAmount" type="number" min="500" step="100" placeholder="Минимум 500">
    <div class="labelrow"><span>АДРЕС</span></div>
    <input class="dep-input" id="wdAddress" type="text" placeholder="Вставь адрес TON...">
    <div class="dep-rate"><span>Получишь</span><b id="wdCredit">0.000000 TON</b></div>
    <button class="dep-btn" id="submitWithdraw">Создать заявку</button>
  </div>
</div>

<script>
(()=> {
 const API_BASE = 'https://orbit-api-p83r.onrender.com'; 
 const tg = window.Telegram?.WebApp;
 if (tg) { tg.ready(); tg.expand(); try { tg.setHeaderColor('#0a0506'); tg.setBackgroundColor('#0a0506'); } catch(e){} }
 const $ = id => document.getElementById(id);
 const fmt = n => Math.floor(n).toLocaleString('ru-RU');
 const initData = tg?.initData || '';

 if (!initData) {
   document.body.innerHTML = '<div style="padding:60px 20px;text-align:center;color:#aaa;font-size:14px">Открой это приложение через Telegram</div>';
   return;
 }

 let balance = 0;
 let pollTimer = null;
 let lastStatus = null;
 let historyData = [];
 let lastRoundId = null;
 
 let localStartTime = 0;
 let isRunning = false;
 let currentBetAmt = 0;
 let hasActiveBet = false;
 let cachedHistoryHTML = '';
 let explosionEndTime = 0;
 
 let currentMinesGame = null;
 let currentMinesMultiplier = 1.0;
 let isMinesPlaying = false;
 let minesResetTimeout = null;
 let isMinesAnimationPlaying = false; 

 const P0 = { x: 30, y: 180 };
 const P1 = { x: 100, y: 180 };
 const P2 = { x: 250, y: 50 };
 const P3 = { x: 370, y: 30 };

 let boxesData = [
     { id: 1, cost: 100, max_reward: 1000 },
     { id: 2, cost: 500, max_reward: 10000 },
     { id: 3, cost: 2000, max_reward: 50000 }
 ];

 const starsBg = $('starsBg');
 for(let i=0; i<30; i++) {
     let star = document.createElement('div');
     star.className = 'star-dot';
     let size = Math.random() * 3 + 1;
     star.style.width = size + 'px';
     star.style.height = size + 'px';
     star.style.top = Math.random() * 100 + '%';
     star.style.left = Math.random() * 100 + '%';
     star.style.opacity = Math.random() * 0.8 + 0.2;
     star.style.animation = `fly-left ${Math.random() * 2 + 1}s linear infinite`;
     star.style.animationDelay = `-${Math.random() * 2}s`;
     starsBg.appendChild(star);
 }

 const autoToggle = $('autoToggle');
 const autoTargetInput = $('autoTarget');
 const autoInputRow = $('autoInputRow');

 autoToggle.onchange = () => {
     if (autoToggle.checked) {
         autoInputRow.style.opacity = '1';
         autoTargetInput.disabled = false;
     } else {
         autoInputRow.style.opacity = '0.5';
         autoTargetInput.disabled = true;
     }
 };

 async function api(path, opts={}) {
   const r = await fetch(API_BASE + path, {
     ...opts,
     headers: { 'Authorization': 'tma ' + initData, 'Content-Type': 'application/json', ...(opts.headers||{}) }
   });
   if (!r.ok) {
     const txt = await r.text();
     let msg = txt;
     try { msg = JSON.parse(txt).detail || txt; } catch(e){}
     throw new Error(msg);
   }
   return r.json();
 }

 function renderBalance(){ $('balance').textContent = fmt(balance); }

 function getBezierPoint(t) {
     const mt = 1 - t;
     const x = mt*mt*mt*P0.x + 3*mt*mt*t*P1.x + 3*mt*t*t*P2.x + t*t*t*P3.x;
     const y = mt*mt*mt*P0.y + 3*mt*mt*t*P1.y + 3*mt*t*t*P2.y + t*t*t*P3.y;
     return { x, y };
 }

 function getBezierAngle(t) {
     const mt = 1 - t;
     const dx = 3*mt*mt*(P1.x - P0.x) + 6*mt*t*(P2.x - P1.x) + 3*t*t*(P3.x - P2.x);
     const dy = 3*mt*mt*(P1.y - P0.y) + 6*mt*t*(P2.y - P1.y) + 3*t*t*(P3.y - P2.y);
     return Math.atan2(dy, dx) * 180 / Math.PI; 
 }

 function resetArena(){
   const startPt = getBezierPoint(0);
   $('flightPathLine').setAttribute('d', `M ${startPt.x} ${startPt.y}`);
   
   $('rocketGroup').setAttribute('transform', `translate(${startPt.x}, ${startPt.y}) rotate(${getBezierAngle(0)})`);
   $('rocketGroup').style.opacity = '1';
   
   $('explosion').classList.remove('active');
   $('mult').className = 'mult';
   $('starsBg').classList.remove('active');
 }

 function setPlay(text, disabled, cashoutStyle=false){
   const btn = $('play');
   btn.textContent = text;
   btn.disabled = disabled;
   btn.classList.toggle('cashout', cashoutStyle);
 }

 function renderIdle(){
   isRunning = false;
   lastStatus = 'idle';
   $('mult').firstChild.textContent = '1.00x';
   $('status').textContent = 'ОЖИДАНИЕ';
   $('countdown').textContent = '';
   setPlay('СТАВКА', true, false);
   resetArena();
 }

 function renderWaiting(r, b){
   if (Date.now() < explosionEndTime) return;
   
   isRunning = false;
   if (lastStatus !== 'waiting') {
       resetArena();
       lastStatus = 'waiting';
   }
   $('mult').firstChild.textContent = '1.00x';
   $('status').textContent = 'ОЖИДАНИЕ';
   const sec = Math.max(0, Math.ceil(r.remaining));
   $('countdown').innerHTML = 'Запуск через <b>'+sec+'</b> сек';
   
   if (b) {
       hasActiveBet = true;
       if ($('play').textContent !== '...') {
           setPlay('ПРИНЯТА: ' + fmt(b.amount), true, false);
       }
   } else {
       hasActiveBet = false;
       if ($('play').textContent !== '...') {
           setPlay('СТАВКА', false, false);
       }
   }
 }

 function renderRunning(r, b){
   if (!isRunning) {
     isRunning = true;
     localStartTime = new Date(r.start_time).getTime();
     $('starsBg').classList.add('active');
   }
   lastStatus = 'running';
   $('status').textContent = 'РАУНД ИДЁТ';
   $('countdown').innerHTML = 'Забери до краша!';
   
   if (b && b.status === 'active') {
       hasActiveBet = true;
       currentBetAmt = b.amount;
       if ($('play').textContent !== '...' && !$('play').textContent.includes('ВЫ ЗАБРАЛИ')) {
           setPlay('ЗАБРАТЬ', false, true);
       }
   } else if (b && b.status === 'cashed') {
       hasActiveBet = true;
       if ($('play').textContent !== '...' && !$('play').textContent.includes('ВЫ ЗАБРАЛИ')) {
           setPlay('ВЫ ЗАБРАЛИ: ' + fmt(b.payout), true, false);
       }
   } else {
       hasActiveBet = false;
       if ($('play').textContent !== '...') {
           setPlay('ОЖИДАНИЕ', true, false);
       }
   }
 }

 function triggerExplosion(crashVal, pt) {
   if (lastStatus === 'crashed') return;
   isRunning = false;
   lastStatus = 'crashed';
   explosionEndTime = Date.now() + 2500;
   
   $('rocketGroup').style.opacity = '0';
   
   const leftPct = (pt.x / 400) * 100;
   const topPct = (pt.y / 210) * 100;
   
   $('explosion').style.left = leftPct + '%';
   $('explosion').style.top = topPct + '%';
   $('explosion').classList.add('active');
   $('starsBg').classList.remove('active');
   
   $('mult').className = 'mult crashed';
   $('mult').firstChild.textContent = Number(crashVal).toFixed(2) + 'x';
   $('status').textContent = 'УПАЛА';
   
   $('arena').classList.add('shake');
   setTimeout(() => $('arena').classList.remove('shake'), 400);
   $('countdown').textContent = '';
   
   setPlay('ОЖИДАНИЕ', true, false);
 }

 function updateHistoryStrip() {
   if (!historyData.length) return;
   $('historyStrip').innerHTML = historyData.slice(0, 10).map(h => {
     let cls = '';
     if (h.status === 'crashed' || h.status === 'lost') cls = h.mult >= 10 ? 'high' : 'crashed';
     else cls = 'win'; 
     const val = isNaN(h.mult) ? 1.00 : Number(h.mult);
     return `<div class="history-badge ${cls}">${val.toFixed(2)}x</div>`;
   }).join('');
 }

 async function fetchLiveFeed() {
   try {
     const res = await fetch(API_BASE + '/api/feed');
     const data = await res.json();
     if (data.feed && data.feed.length > 0) {
       $('liveFeed').innerHTML = data.feed.map(f => {
         const name = f.username ? '@' + f.username : (f.first_name || 'Игрок');
         
         if (f.status === 'pending') {
             return `<div class="feed-item">
               <span class="feed-user">${name}</span>
               <span class="feed-bet">${f.bet} ⚜</span>
               <span class="feed-mult" style="color:var(--muted)">⏳ ЖДЕТ</span>
             </div>`;
         } 
         else if (f.status === 'active') {
             return `<div class="feed-item flying">
               <span class="feed-user">${name}</span>
               <span class="feed-bet">${f.bet} ⚜</span>
               <span class="feed-mult">✈️ В ПОЛЕТЕ</span>
             </div>`;
         }
         else if (f.status === 'cashed') {
           const mult = Number(f.cashout_multiplier).toFixed(2);
           return `<div class="feed-item win">
             <span class="feed-user">${name}</span>
             <span class="feed-bet">${f.bet} ⚜</span>
             <span class="feed-mult">+${f.payout} ⚜ (${mult}x)</span>
           </div>`;
         } else {
           return `<div class="feed-item loss">
             <span class="feed-user">${name}</span>
             <span class="feed-bet">${f.bet} ⚜</span>
             <span class="feed-mult">−${f.bet} ⚜</span>
           </div>`;
         }
       }).join('');
     } else {
       $('liveFeed').innerHTML = '<div class="muted" style="text-align:center;font-size:11px;padding:10px">Пока нет ставок</div>';
     }
   } catch(e) {}
 }

 function animate() {
   if (isRunning) {
     const elapsed = (Date.now() - localStartTime) / 1000;
     const m = 1.00 + (Math.floor(elapsed * (100 / 6.0)) * 0.01);
     $('mult').firstChild.textContent = m.toFixed(2) + 'x';
     
     const t = Math.min(1, Math.log2(Math.max(1, m)) / 5);
     const pt = getBezierPoint(t);
     const angle = getBezierAngle(t);
     
     let d = `M ${P0.x} ${P0.y} `;
     const steps = 50;
     for (let i = 1; i <= steps; i++) {
         const tt = (i / steps) * t;
         const p = getBezierPoint(tt);
         d += `L ${p.x} ${p.y} `;
     }
     $('flightPathLine').setAttribute('d', d);
     
     const shakeX = (Math.random() - 0.5) * 2;
     const shakeY = (Math.random() - 0.5) * 2;
     $('rocketGroup').setAttribute('transform', `translate(${pt.x + shakeX}, ${pt.y + shakeY}) rotate(${angle})`);
     
     if (lastStatus === 'running' && hasActiveBet && $('play').textContent.includes('ЗАБРАТЬ')) {
       const winAmount = Math.floor(currentBetAmt * m);
       $('play').textContent = 'ЗАБРАТЬ · ' + fmt(winAmount);
     }
   }
   requestAnimationFrame(animate);
 }

 async function loadHistory() {
   try {
     const me = await api('/api/me');
     const rows = (me.history||[]).map(h => {
       const isWin = h.status === 'cashed';
       const isLoss = h.status === 'lost' || h.status === 'crashed';
       const cls = isWin ? 'positive' : isLoss ? 'negative' : '';
       const m = h.cashout_multiplier || h.crash_point || '';
       
       let res = '';
       if (isWin) {
           let payoutAmt = h.payout;
           if (!payoutAmt && h.cashout_multiplier) {
               payoutAmt = Math.floor(h.bet * h.cashout_multiplier);
           }
           res = '+' + fmt(payoutAmt);
       } else if (isLoss) {
           res = '−' + fmt(h.bet);
       } else {
           res = h.status;
       }
       return `<div class="history-item"><span>${m?Number(m).toFixed(2)+'x':''}</span><b class="${cls}">${res} ⚜</b></div>`;
     }).join('');

     const boxRows = (me.boxes||[]).map(b => {
         if (b.reward > 0) {
             return `<div class="history-item"><span>📦 Бокс #${b.box_type}</span><b class="positive">+${fmt(b.reward)} ⚜</b></div>`;
         } else {
             return `<div class="history-item"><span>📦 Бокс #${b.box_type}</span><b class="negative">−${fmt(b.cost)} ⚜</b></div>`;
         }
     }).join('');

     const minesRows = (me.mines||[]).map(m => {
         if (m.status === 'cashed') {
             return `<div class="history-item"><span>💣 Мульти: ${Number(m.multiplier).toFixed(2)}x</span><b class="positive">+${fmt(m.payout)} ⚜</b></div>`;
         } else {
             return `<div class="history-item"><span>💣 Взрыв</span><b class="negative">−${fmt(m.bet)} ⚜</b></div>`;
         }
     }).join('');

     cachedHistoryHTML = `
        <h3 style="font-size:13px;margin-bottom:8px;color:var(--gold)">Ракетка</h3>
        ${rows || '<div class="muted">Нет ставок</div>'}
        <h3 style="font-size:13px;margin:16px 0 8px;color:var(--gold)">Боксы</h3>
        ${boxRows || '<div class="muted">Нет открытий</div>'}
        <h3 style="font-size:13px;margin:16px 0 8px;color:var(--gold)">Мины</h3>
        ${minesRows || '<div class="muted">Нет игр</div>'}
     `;
     return cachedHistoryHTML;
   } catch(e) {
     return '<div class="muted">Ошибка загрузки</div>';
   }
 }

 async function poll(){
   try {
     const s = await api('/api/state');
     balance = s.balance;
     renderBalance();
     
     const r = s.round;
     const b = s.bet;
     const m = s.mines;
     
     if (m) {
         if (!currentMinesGame || currentMinesGame.id !== m.id) {
             currentMinesGame = m;
             isMinesPlaying = true;
             $('minesSetup').style.display = 'none';
             $('minesGame').style.display = 'block';
             $('minesStatusTag').textContent = 'В ИГРЕ';
             $('minesStatusTag').style.color = 'var(--green)';
             renderMinesBoard();
         }
         currentMinesMultiplier = m.multiplier;
     } else {
         if (isMinesPlaying && !isMinesAnimationPlaying) {
             isMinesPlaying = false;
             currentMinesGame = null;
             $('minesSetup').style.display = 'block';
             $('minesGame').style.display = 'none';
             $('minesStartBtn').textContent = 'НАЧАТЬ';
             $('minesStartBtn').disabled = false;
             $('minesStatusTag').textContent = 'ЖДЕТ';
             $('minesStatusTag').style.color = 'var(--gold-light)';
             $('minesCashoutBtn').style.background = '';
         }
     }
     
     if (!r) {
       renderIdle();
       return;
     }
     
     if (r.status === 'waiting') {
       renderWaiting(r, b);
     } 
     else if (r.status === 'running') {
       renderRunning(r, b);
     } 
     else if (r.status === 'crashed') {
       if (lastRoundId !== r.id) {
           lastRoundId = r.id;
           historyData.unshift({ mult: r.crash_point, status: 'crashed' });
           historyData = historyData.slice(0, 20);
           updateHistoryStrip();
           loadHistory();
       }
       const t = Math.min(1, Math.log2(Math.max(1, Number(r.crash_point))) / 5);
       const pt = getBezierPoint(t);
       triggerExplosion(r.crash_point, pt);
     }
     
   } catch(e) {
     console.error(e);
   }
   pollTimer = setTimeout(poll, 500);
 }

 async function placeBet(){
   const bet = Math.floor(Number($('bet').value));
   const isAuto = $('autoToggle').checked;
   const auto = isAuto ? parseFloat($('autoTarget').value) : null;
   
   if (!Number.isFinite(bet) || bet < 10) { $('status').textContent = 'МИН 10'; return; }
   if (isAuto && (!Number.isFinite(auto) || auto < 1.01)) { $('status').textContent = 'АВТО ≥ 1.01x'; return; }
   if (bet > balance) { $('status').textContent = 'МАЛО'; return; }
   
   try {
     setPlay('...', true, false);
     const res = await api('/api/bet', { method: 'POST', body: JSON.stringify({ amount: bet, auto_cashout: auto }) });
     balance = res.balance; renderBalance();
     currentBetAmt = bet;
     hasActiveBet = true;
     setPlay('ПРИНЯТА: ' + fmt(bet), true, false);
   } catch(e) {
     $('status').textContent = 'ОШИБКА: '+e.message;
     poll();
   }
 }

 async function doCashout(){
   try {
     setPlay('...', true, false);
     const res = await api('/api/cashout', { method: 'POST' });
     balance = res.balance; renderBalance();
     hasActiveBet = true; 
     setPlay('ЗАБРАЛИ: ' + fmt(res.payout), true, false);
   } catch(e) {
     $('status').textContent = 'ОШИБКА: '+e.message;
     poll();
   }
 }

 $('play').addEventListener('click', () => {
   const btnText = $('play').textContent;
   if (btnText === 'СТАВКА') {
       placeBet();
   } else if (btnText.includes('ЗАБРАТЬ')) {
       doCashout();
   }
 });

 $('plus').onclick = () => { $('bet').value = Math.max(10, Number($('bet').value||0)+10); };
 $('minus').onclick = () => { $('bet').value = Math.max(10, Number($('bet').value||0)-10); };

 // ============ ЛОГИКА БОКСОВ ============
 
 const getBoxSVG = (type) => {
     const isRare = type === 2;
     const isEpic = type === 3;
     
     const bgColor = isEpic ? '#3a0a10' : (isRare ? '#2b0d12' : '#14090b');
     const goldColor = isEpic ? '#F5D77B' : (isRare ? '#D4AF37' : '#8a5a19');
     
     return `
     <svg class="box-svg ${isEpic ? 'box-epic' : isRare ? 'box-rare' : 'box-common'}" viewBox="0 0 100 100">
         <defs>
             <linearGradient id="boxGrad${type}" x1="0%" y1="0%" x2="0%" y2="100%">
                 <stop offset="0%" stop-color="${bgColor}" />
                 <stop offset="100%" stop-color="#050203" />
             </linearGradient>
             <linearGradient id="goldGrad${type}" x1="0%" y1="0%" x2="100%" y2="100%">
                 <stop offset="0%" stop-color="#FFF5C2" />
                 <stop offset="50%" stop-color="${goldColor}" />
                 <stop offset="100%" stop-color="#5B3B0C" />
             </linearGradient>
         </defs>
         
         <ellipse cx="50" cy="90" rx="35" ry="10" fill="rgba(0,0,0,0.8)"/>
         
         <rect x="20" y="45" width="60" height="40" rx="4" fill="url(#boxGrad${type})" stroke="url(#goldGrad${type})" stroke-width="${isEpic ? 3 : 2}"/>
         
         <path d="M 15 45 L 50 25 L 85 45 L 50 55 Z" fill="url(#boxGrad${type})" stroke="url(#goldGrad${type})" stroke-width="${isEpic ? 3 : 2}" stroke-linejoin="round"/>
         <path d="M 15 45 Q 50 55 85 45 L 85 50 Q 50 60 15 50 Z" fill="url(#goldGrad${type})" />
         
         ${isEpic ? `
             <rect x="40" y="48" width="20" height="15" rx="2" fill="url(#goldGrad${type})"/>
             <path d="M 20 45 L 30 50 L 30 60 L 20 55 Z" fill="url(#goldGrad${type})"/>
             <path d="M 80 45 L 70 50 L 70 60 L 80 55 Z" fill="url(#goldGrad${type})"/>
         ` : isRare ? `
             <rect x="42" y="48" width="16" height="12" rx="1" fill="url(#goldGrad${type})"/>
             <path d="M 20 45 L 25 48 L 25 55 L 20 52 Z" fill="url(#goldGrad${type})"/>
             <path d="M 80 45 L 75 48 L 75 55 L 80 52 Z" fill="url(#goldGrad${type})"/>
         ` : `
             <rect x="45" y="50" width="10" height="8" rx="1" fill="url(#goldGrad${type})"/>
         `}
         
         <g transform="translate(45, 50) scale(0.4)" fill="${isEpic ? '#14090b' : '#050203'}">
             <path d="M50 10 C40 30 20 20 15 45 C25 40 35 50 40 65 C30 65 20 75 15 90 C30 80 45 80 50 90 C55 80 70 80 85 90 C80 75 70 65 60 65 C65 50 75 40 85 45 C80 20 60 30 50 10 Z" />
         </g>
     </svg>
     `;
 };

 function renderBoxes() {
     $('boxesGrid').innerHTML = boxesData.map(b => `
        <div class="box-card" onclick="openRoulette(${b.id}, ${b.cost})">
            ${getBoxSVG(b.id)}
            <div class="box-reward">До ${fmt(b.max_reward)} ⚜</div>
            <div class="box-cost">${fmt(b.cost)} ⚜</div>
        </div>
     `).join('');
 }

 let spinning = false;
 let currentBoxId = 1;
 let currentBoxCost = 100;
 let spinTimeout1 = null;
 let spinTimeout2 = null;

 window.openRoulette = (boxId, cost) => {
     if (spinning) return;
     if (balance < cost) { alert('Недостаточно средств!'); return; }
     
     clearTimeout(spinTimeout1);
     clearTimeout(spinTimeout2);
     spinning = false;
     
     currentBoxId = boxId;
     currentBoxCost = cost;
     
     $('rouletteTitle').textContent = 'Открытие бокса';
     $('rouletteResult').style.opacity = '0';
     $('rouletteResult').textContent = '0 ⚜';
     
     $('spinBtn').style.display = 'block';
     $('spinBtn').disabled = false;
     $('spinBtn').textContent = 'Открыть за ' + fmt(cost) + ' ⚜';
     
     $('closeRouletteBtn').style.display = 'none';
     
     const pool = boxId === 1 ? [0, 50, 100, 150, 500, 1000] : boxId === 2 ? [0, 200, 500, 800, 2500, 10000] : [0, 500, 2000, 5000, 10000, 50000];
     let initialHtml = '';
     for(let i=0; i<30; i++) {
         let fake = pool[Math.floor(Math.random() * pool.length)];
         initialHtml += `<div class="roulette-item">${fake} ⚜</div>`;
     }
     $('rouletteTrack').innerHTML = initialHtml;
     
     $('rouletteTrack').style.transition = 'none';
     $('rouletteTrack').style.transform = 'translateX(0px)';
     
     $('rouletteModal').classList.add('open');
     
     setTimeout(() => {
         const itemWidth = 80;
         const containerWidth = $('rouletteTrack').parentElement.clientWidth || 300;
         const centerOffset = containerWidth / 2 - itemWidth / 2;
         $('rouletteTrack').style.transform = `translateX(${centerOffset - (10 * itemWidth)}px)`;
     }, 10);
 };

 $('closeRouletteBtn').onclick = () => {
     spinning = false;
     clearTimeout(spinTimeout1);
     clearTimeout(spinTimeout2);
     $('rouletteModal').classList.remove('open');
 };

 $('spinBtn').onclick = async () => {
     if (spinning) return;
     spinning = true;
     $('spinBtn').disabled = true;
     $('spinBtn').textContent = 'Крутим...';
     
     try {
         const res = await api('/api/boxes/spin', { method: 'POST', body: JSON.stringify({ box_id: currentBoxId }) });
         balance = res.balance;
         renderBalance();
         const winAmount = res.reward;
         
         const itemsCount = 50;
         const winIndex = 45;
         
         let html = '';
         const pool = currentBoxId === 1 ? [0, 50, 100, 150, 500, 1000] : currentBoxId === 2 ? [0, 200, 500, 800, 2500, 10000] : [0, 500, 2000, 5000, 10000, 50000];
         
         for (let i = 0; i < itemsCount; i++) {
             if (i === winIndex) {
                 html += `<div class="roulette-item" style="color:var(--green);">${winAmount} ⚜</div>`;
             } else {
                 const fake = pool[Math.floor(Math.random() * pool.length)];
                 html += `<div class="roulette-item">${fake} ⚜</div>`;
             }
         }
         
         $('rouletteTrack').style.transition = 'none';
         $('rouletteTrack').style.transform = 'translateX(0px)';
         $('rouletteTrack').innerHTML = html;
         
         spinTimeout1 = setTimeout(() => {
             const itemWidth = 80;
             const centerOffset = $('rouletteTrack').parentElement.clientWidth / 2 - itemWidth / 2;
             const targetX = -(winIndex * itemWidth) + centerOffset + (Math.random() * 40 - 20);
             
             $('rouletteTrack').style.transition = 'transform 3.5s cubic-bezier(0.15, 0.85, 0.15, 1)';
             $('rouletteTrack').style.transform = `translateX(${targetX}px)`;
             
             spinTimeout2 = setTimeout(() => {
                 spinning = false;
                 $('rouletteResult').textContent = winAmount > 0 ? `+${fmt(winAmount)} ⚜` : `Пусто`;
                 $('rouletteResult').style.color = winAmount > 0 ? 'var(--green)' : 'var(--red)';
                 $('rouletteResult').style.opacity = '1';
                 
                 $('spinBtn').style.display = 'none';
                 $('closeRouletteBtn').style.display = 'block';
                 loadHistory();
             }, 3600);
             
         }, 50);
         
     } catch(e) {
         alert('Ошибка: ' + e.message);
         spinning = false;
         $('spinBtn').style.display = 'none';
         $('closeRouletteBtn').style.display = 'block';
     }
 };

 // ШАНСЫ
 $('showChancesBtn').onclick = async () => {
     $('chancesModal').classList.add('open');
     updateChancesUI(1);
 };
 $('chancesClose').onclick = () => $('chancesModal').classList.remove('open');

 function updateChancesUI(boxId) {
     const chancesMap = {
         1: [ {r: 0, c: '25%'}, {r: 50, c: '30%'}, {r: 100, c: '25%'}, {r: 150, c: '15%'}, {r: 500, c: '4%'}, {r: 1000, c: '1%'} ],
         2: [ {r: 0, c: '30%'}, {r: 200, c: '30%'}, {r: 500, c: '25%'}, {r: 800, c: '10%'}, {r: 2500, c: '4%'}, {r: 10000, c: '1%'} ],
         3: [ {r: 0, c: '40%'}, {r: 500, c: '25%'}, {r: 2000, c: '20%'}, {r: 5000, c: '10%'}, {r: 10000, c: '4%'}, {r: 50000, c: '1%'} ]
     };
     
     $('chancesList').innerHTML = chancesMap[boxId].map(item => `
         <div style="display:flex; justify-content:space-between; padding:8px 12px; background:var(--panel2); border-radius:8px; border:1px solid var(--line);">
             <span>${item.r} ⚜</span>
             <b style="color:var(--gold);">${item.c}</b>
         </div>
     `).join('');
 }
 document.querySelectorAll('[data-cbox]').forEach(b => b.onclick = () => {
     document.querySelectorAll('[data-cbox]').forEach(x => x.classList.toggle('active', x === b));
     updateChancesUI(Number(b.dataset.cbox));
 });

 // ============ ЛОГИКА МИН ============
 
 $('minesMinus').onclick = () => { $('minesBet').value = Math.max(10, Number($('minesBet').value||0)-10); };
 $('minesPlus').onclick = () => { $('minesBet').value = Math.max(10, Number($('minesBet').value||0)+10); };

 $('minesStartBtn').onclick = async () => {
     if ($('minesStartBtn').disabled) return;
     const bet = Math.floor(Number($('minesBet').value));
     const mines = Number($('minesCount').value);
     if (bet < 10) { alert('Минимальная ставка 10 ⚜'); return; }
     if (bet > balance) { alert('Недостаточно средств'); return; }
     
     try {
         clearTimeout(minesResetTimeout); 
         $('minesStartBtn').textContent = '...';
         $('minesStartBtn').disabled = true;
         
         const res = await api('/api/mines/start', { method: 'POST', body: JSON.stringify({ bet, mines_count: mines }) });
         balance = res.balance;
         renderBalance();
         
         $('minesSetup').style.display = 'none';
         $('minesGame').style.display = 'block';
         $('minesResultText').textContent = '';
         $('minesStatusTag').textContent = 'В ИГРЕ';
         $('minesStatusTag').style.color = 'var(--green)';
         
         currentMinesGame = { id: res.game_id, bet: bet, mines_count: mines, opened_cells: [], multiplier: 1.00 };
         currentMinesMultiplier = 1.00;
         renderMinesBoard();
         
     } catch(e) {
         alert('Ошибка: ' + e.message);
     } finally {
         $('minesStartBtn').textContent = 'НАЧАТЬ';
         $('minesStartBtn').disabled = false;
     }
 };

 function renderMinesBoard() {
     const grid = $('minesGrid');
     grid.innerHTML = '';
     
     for (let i = 0; i < 25; i++) {
         const cell = document.createElement('div');
         cell.className = 'mines-cell';
         
         if (currentMinesGame.opened_cells.includes(i)) {
             cell.classList.add('revealed');
         } else {
             cell.onclick = () => handleMinesCellClick(i, cell);
         }
         
         grid.appendChild(cell);
     }
     
     $('minesMult').textContent = currentMinesMultiplier.toFixed(2) + 'x';
     const winAmount = Math.floor(currentMinesGame.bet * currentMinesMultiplier);
     $('minesCashoutBtn').textContent = 'ЗАБРАТЬ ' + fmt(winAmount) + ' ⚜';
     $('minesCashoutBtn').disabled = currentMinesGame.opened_cells.length === 0;
 }

 async function handleMinesCellClick(index, cellElement) {
     if (!currentMinesGame || currentMinesGame.opened_cells.includes(index) || cellElement.classList.contains('revealed')) return;
     
     try {
         cellElement.style.pointerEvents = 'none';
         const res = await api('/api/mines/reveal', { method: 'POST', body: JSON.stringify({ cell_index: index }) });
         
         if (res.is_mine) {
             isMinesAnimationPlaying = true; 
             cellElement.classList.add('mine');
             $('minesStatusTag').textContent = 'ВЗРЫВ';
             $('minesStatusTag').style.color = 'var(--red)';
             $('minesMult').textContent = '0.00x';
             $('minesResultText').textContent = 'Вы подорвались на мине!';
             $('minesCashoutBtn').disabled = true;
             $('minesCashoutBtn').textContent = 'ПОТЕРЯНО';
             $('minesCashoutBtn').style.background = 'var(--red)';
             
             document.querySelectorAll('.mines-cell:not(.revealed)').forEach((c, i) => {
                 setTimeout(() => {
                     if (i % 3 === 0) c.style.background = 'rgba(255,113,133,0.3)';
                 }, i * 50);
             });
             
             minesResetTimeout = setTimeout(() => {
                 isMinesAnimationPlaying = false; 
                 isMinesPlaying = false;
                 currentMinesGame = null;
                 $('minesSetup').style.display = 'block';
                 $('minesGame').style.display = 'none';
                 $('minesStartBtn').textContent = 'НАЧАТЬ';
                 $('minesStartBtn').disabled = false;
                 $('minesStatusTag').textContent = 'ЖДЕТ';
                 $('minesStatusTag').style.color = 'var(--gold-light)';
                 $('minesCashoutBtn').style.background = '';
                 loadHistory();
                 poll();
             }, 2500);
             
         } else {
             cellElement.classList.add('revealed');
             currentMinesMultiplier = res.multiplier;
             currentMinesGame.opened_cells.push(index);
             
             $('minesMult').textContent = currentMinesMultiplier.toFixed(2) + 'x';
             const winAmount = Math.floor(currentMinesGame.bet * currentMinesMultiplier);
             $('minesCashoutBtn').textContent = 'ЗАБРАТЬ ' + fmt(winAmount) + ' ⚜';
             $('minesCashoutBtn').disabled = false;
             $('minesResultText').textContent = 'Найдено безопасных: ' + currentMinesGame.opened_cells.length;
             
             if (res.auto_win) {
                 isMinesAnimationPlaying = true; 
                 $('minesResultText').textContent = 'Вы открыли все безопасные клетки!';
                 $('minesCashoutBtn').disabled = true;
                 $('minesCashoutBtn').textContent = 'ВЫИГРАНО +' + fmt(res.payout) + ' ⚜';
                 $('minesCashoutBtn').style.background = 'var(--green)';
                 
                 minesResetTimeout = setTimeout(() => {
                     isMinesAnimationPlaying = false; 
                     isMinesPlaying = false;
                     currentMinesGame = null;
                     $('minesSetup').style.display = 'block';
                     $('minesGame').style.display = 'none';
                     $('minesStartBtn').textContent = 'НАЧАТЬ';
                     $('minesStartBtn').disabled = false;
                     $('minesStatusTag').textContent = 'ЖДЕТ';
                     $('minesStatusTag').style.color = 'var(--gold-light)';
                     $('minesCashoutBtn').style.background = '';
                     loadHistory();
                     poll();
                 }, 2500);
             }
         }
     } catch(e) {
         console.error(e);
         cellElement.style.pointerEvents = 'auto';
     }
 }

 $('minesCashoutBtn').onclick = async () => {
     if (!currentMinesGame || currentMinesGame.opened_cells.length === 0 || $('minesCashoutBtn').disabled) return;
     
     try {
         isMinesAnimationPlaying = true; 
         $('minesCashoutBtn').disabled = true;
         $('minesCashoutBtn').textContent = '...';
         
         const res = await api('/api/mines/cashout', { method: 'POST' });
         balance = res.balance;
         renderBalance();
         
         $('minesResultText').textContent = 'Успешный вывод!';
         $('minesCashoutBtn').textContent = 'ВЫИГРАНО +' + fmt(res.payout) + ' ⚜';
         $('minesCashoutBtn').style.background = 'var(--green)';
         $('minesStatusTag').textContent = 'ВЫИГРАЛ';
         
         minesResetTimeout = setTimeout(() => {
             isMinesAnimationPlaying = false; 
             isMinesPlaying = false;
             currentMinesGame = null;
             $('minesSetup').style.display = 'block';
             $('minesGame').style.display = 'none';
             $('minesStartBtn').textContent = 'НАЧАТЬ';
             $('minesStartBtn').disabled = false;
             $('minesStatusTag').textContent = 'ЖДЕТ';
             $('minesStatusTag').style.color = 'var(--gold-light)';
             $('minesCashoutBtn').style.background = '';
             loadHistory();
             poll();
         }, 2000);
         
     } catch(e) {
         isMinesAnimationPlaying = false; 
         alert('Ошибка: ' + e.message);
         $('minesCashoutBtn').disabled = false;
         renderMinesBoard();
     }
 };

 // СВАЙП МЕЖДУ ИГРАМИ
 $('tab-rocket').onclick = () => {
     $('tab-rocket').classList.add('active');
     $('tab-boxes').classList.remove('active');
     $('tab-mines').classList.remove('active');
     $('gamesTrack').style.transform = 'translateX(0%)';
 };
 $('tab-boxes').onclick = () => {
     $('tab-boxes').classList.add('active');
     $('tab-rocket').classList.remove('active');
     $('tab-mines').classList.remove('active');
     $('gamesTrack').style.transform = 'translateX(-33.333%)';
 };
 $('tab-mines').onclick = () => {
     $('tab-mines').classList.add('active');
     $('tab-rocket').classList.remove('active');
     $('tab-boxes').classList.remove('active');
     $('gamesTrack').style.transform = 'translateX(-66.666%)';
 };

 document.querySelectorAll('.tab').forEach(b => b.onclick = async () => {
   document.querySelectorAll('.tab').forEach(x => x.classList.toggle('active', x === b));
   const tab = b.dataset.tab;
   
   if (tab === 'game') {
     $('panel').innerHTML = '<h3>Как играть</h3><div class="muted">Выбери игру и сделай ставку.</div>';
   } 
   else if (tab === 'history') {
     if (cachedHistoryHTML) {
         $('panel').innerHTML = '<h3>История</h3>' + cachedHistoryHTML;
     } else {
         $('panel').innerHTML = '<h3>История</h3><div id="histContent">Загрузка...</div>';
         $('histContent').innerHTML = await loadHistory();
     }
   } 
   else {
     try {
       const me = await api('/api/me');
       let html = `<h3>Профиль</h3><div class="muted" style="margin-bottom:10px">Баланс: ${fmt(balance)} ⚜</div><h3 style="font-size:13px;margin-top:12px; color:var(--gold);">Пополнения</h3>`;
       const paid = (me.deposits || []).filter(d => d.status === 'paid');
       if (paid.length === 0) { html += '<div class="muted">Пока нет.</div>'; } 
       else {
         paid.forEach(d => {
           const inAmount = Number(d.amount_in).toFixed(0) + ' ' + d.currency;
           html += `<div class="history-item"><span>${inAmount}</span><b class="positive">+${fmt(d.amount_credit)} ⚜</b></div>`;
         });
       }
       
       // ВЫВОДЫ
       html += `<h3 style="font-size:13px;margin-top:12px; color:var(--gold);">Выводы</h3>`;
       const wds = (me.withdrawals || []);
       if (wds.length === 0) { html += '<div class="muted">Пока нет.</div>'; }
       else {
           wds.forEach(w => {
               let statusText = w.status === 'pending' ? '⏳ Ожидает' : w.status === 'paid' ? '✅ Выплачено' : '❌ Отклонено';
               let cls = w.status === 'paid' ? 'positive' : w.status === 'rejected' ? 'negative' : '';
               html += `<div class="history-item" style="flex-direction: column; align-items: flex-start; gap: 4px;">
                   <div style="display:flex; justify-content:space-between; width:100%;">
                       <span>TXID: <code style="color:#aaa; font-size:10px;">${w.transaction_id}</code></span>
                       <b class="${cls}">${statusText}</b>
                   </div>
                   <div style="display:flex; justify-content:space-between; width:100%; font-size:10px; color:var(--muted);">
                       <span>${w.amount_debit} ⚜ → ${Number(w.amount_out).toFixed(4)} ${w.currency}</span>
                       <span>${new Date(w.created_at).toLocaleDateString()}</span>
                   </div>
               </div>`;
           });
       }
       
       $('panel').innerHTML = html;
     } catch(e) { $('panel').innerHTML = '<h3>Профиль</h3><div class="muted">Ошибка: ' + e.message + '</div>'; }
   }
 });

 const modal = $('depositModal');
 $('depositBtn').onclick = async () => { modal.classList.add('open'); await loadRates(); };
 $('depositClose').onclick = () => modal.classList.remove('open');
 modal.onclick = (e) => { if (e.target === modal) modal.classList.remove('open'); };

 document.querySelectorAll('[data-deptab]').forEach(b => b.onclick = () => {
   document.querySelectorAll('[data-deptab]').forEach(x => x.classList.toggle('active', x === b));
   const t = b.dataset.deptab;
   $('starsPanel').style.display = t === 'stars' ? 'block' : 'none';
   $('cryptoPanel').style.display = t === 'crypto' ? 'block' : 'none';
 });

 document.querySelectorAll('#starsPanel .dep-quick button').forEach(b => b.onclick = () => {
   $('starsAmount').value = b.dataset.val;
   document.querySelectorAll('#starsPanel .dep-quick button').forEach(x => x.classList.toggle('active', x === b));
   updateStarsCredit();
 });
 $('starsAmount').oninput = updateStarsCredit;

 let currentAsset = 'TON';
 let assetRates = {TON:2200, USDT:400, TRX:60};
 document.querySelectorAll('[data-asset]').forEach(b => b.onclick = () => {
   document.querySelectorAll('[data-asset]').forEach(x => x.classList.toggle('active', x === b));
   currentAsset = b.dataset.asset;
   $('cryptoRate').textContent = '1 ' + currentAsset + ' = ' + (assetRates[currentAsset]||0) + ' ⚜';
   updateCryptoCredit();
 });
 $('cryptoAmount').oninput = updateCryptoCredit;

 let starsRate = 6;
 async function loadRates(){
   try {
     const r = await api('/api/rates');
     starsRate = r.stars_to_orbit;
     assetRates = r.asset_rates;
     $('starsRate').textContent = '1 ⭐ = ' + starsRate + ' ⚜';
     $('cryptoRate').textContent = '1 ' + currentAsset + ' = ' + (assetRates[currentAsset]||0) + ' ⚜';
     updateStarsCredit(); updateCryptoCredit(); updateWdCredit();
   } catch(e){}
 }

 function updateStarsCredit(){
   const a = Math.max(0, Math.floor(Number($('starsAmount').value)||0));
   $('starsCredit').textContent = fmt(a * starsRate) + ' ⚜';
 }
 function updateCryptoCredit(){
   const a = Math.max(0, Number($('cryptoAmount').value)||0);
   const rate = assetRates[currentAsset] || 0;
   $('cryptoCredit').textContent = fmt(a * rate) + ' ⚜';
 }

 $('buyStars').onclick = async () => {
   const amount = Math.floor(Number($('starsAmount').value)||0);
   if (amount < 1) { $('status').textContent = 'МИНИМУМ 1 ⭐'; return; }
   const btn = $('buyStars'); btn.disabled = true; const old = btn.textContent; btn.textContent = '...';
   try {
     const res = await api('/api/deposit/stars/invoice', { method: 'POST', body: JSON.stringify({ amount_stars: amount }) });
     if (tg?.openInvoice) {
       tg.openInvoice(res.invoice_url, async (status) => {
         btn.disabled = false; btn.textContent = old;
         if (status === 'paid') {
           modal.classList.remove('open');
           setTimeout(async () => { try { const me = await api('/api/me'); balance = me.balance; renderBalance(); } catch(e){} }, 1500);
         }
       });
     } else { window.open(res.invoice_url, '_blank'); btn.disabled = false; btn.textContent = old; }
   } catch(e) { $('status').textContent = 'ОШИБКА: ' + e.message; btn.disabled = false; btn.textContent = old; }
 };

 $('buyCrypto').onclick = async () => {
   const amount = Number($('cryptoAmount').value)||0;
   if (amount <= 0) { $('status').textContent = 'ВВЕДИ СУММУ'; return; }
   const btn = $('buyCrypto'); btn.disabled = true; const old = btn.textContent; btn.textContent = '...';
   try {
     const res = await api('/api/deposit/crypto/invoice', { method: 'POST', body: JSON.stringify({ asset: currentAsset, amount }) });
     modal.classList.remove('open');
     if (tg?.openTelegramLink) tg.openTelegramLink(res.pay_url); else window.open(res.pay_url, '_blank');
     $('status').textContent = 'ОЖИДАНИЕ ОПЛАТЫ...';
     btn.disabled = false; btn.textContent = old;
   } catch(e) { $('status').textContent = 'ОШИБКА: ' + e.message; btn.disabled = false; btn.textContent = old; }
 };

 let wdAsset = 'TON';
 const wdModal = $('withdrawModal');
 $('withdrawBtn').onclick = () => { wdModal.classList.add('open'); updateWdCredit(); };
 $('withdrawClose').onclick = () => wdModal.classList.remove('open');
 wdModal.onclick = (e) => { if (e.target === wdModal) wdModal.classList.remove('open'); };

 document.querySelectorAll('[data-wdasset]').forEach(b => b.onclick = () => {
   document.querySelectorAll('[data-wdasset]').forEach(x => x.classList.toggle('active', x === b));
   wdAsset = b.dataset.wdasset;
   $('wdRateLabel').textContent = `1 ${wdAsset} = ${assetRates[wdAsset]} ⚜`;
   $('wdAddress').placeholder = `Вставь адрес ${wdAsset}...`;
   updateWdCredit();
 });

 $('wdAmount').oninput = updateWdCredit;

 function updateWdCredit() {
   const orbit = Number($('wdAmount').value) || 0;
   const rate = assetRates[wdAsset] || 1;
   $('wdCredit').textContent = (orbit / rate).toFixed(6) + ' ' + wdAsset;
 }

 $('submitWithdraw').onclick = async () => {
   const amount = Number($('wdAmount').value);
   const address = $('wdAddress').value.trim();
   const btn = $('submitWithdraw');
   if (amount < 500) { alert('Минимум 500 ⚜'); return; }
   if (address.length < 10) { alert('Введи корректный адрес кошелька'); return; }
   btn.disabled = true; btn.textContent = '...';
   try {
     const res = await api('/api/withdraw/request', { method: 'POST', body: JSON.stringify({ amount_orbit: amount, asset: wdAsset, address: address }) });
     alert(`✅ Заявка создана!\n\nНомер заявки (TXID): ${res.tx_id}\n\nСохраните его для обращения в поддержку.`);
     wdModal.classList.remove('open'); $('wdAmount').value = ''; $('wdAddress').value = '';
     const me = await api('/api/me'); balance = me.balance; renderBalance();
   } catch(e) { alert('Ошибка: ' + e.message); } finally { btn.disabled = false; btn.textContent = 'Создать заявку'; }
 };

 async function boot(){
   if (tg?.initDataUnsafe?.user) {
     const u = tg.initDataUnsafe.user;
     $('avatar').textContent = (u.first_name || 'S').slice(0,1).toUpperCase();
   }
   
   renderBoxes();

   await loadRates();
   
   try {
     const res = await fetch(API_BASE + '/api/boxes/info');
     const data = await res.json();
     if (data.boxes && data.boxes.length > 0) {
         boxesData = data.boxes;
         renderBoxes();
     }
   } catch(e) { console.error('Boxes info error', e); }

   try { const me = await api('/api/me'); balance = me.balance; } catch(e){}
   renderBalance();
   
   await loadHistory();

   try {
     const res = await fetch(API_BASE + '/api/recent-crashes');
     const data = await res.json();
     if (data.crashes) {
         historyData = data.crashes.map(c => ({ mult: c, status: 'crashed' }));
         updateHistoryStrip();
     }
   } catch(e) {}

   poll();
   fetchLiveFeed();
   setInterval(fetchLiveFeed, 1000); 
   requestAnimationFrame(animate);
 }
 boot();
})();
</script>
</body>
</html>
