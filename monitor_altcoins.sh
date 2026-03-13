#!/bin/bash
while true; do
    clear
    echo "📊 MONITORING ALTCOINS - $(date)"
    echo "=================================="
    
    for log in logs/altcoins_final_*.log; do
        if [ -f "$log" ]; then
            echo -e "\n📄 $(basename $log):"
            tail -5 "$log" 2>/dev/null | sed 's/^/  /'
        fi
    done
    
    echo -e "\n🔄 Rafraîchissement toutes les 10s (Ctrl+C pour quitter)"
    sleep 10
done
