;; ======================================================================== ;;
;;  TRON Deadly Discs mods                                                   ;;
;;                                                                           ;;
;;  Each mod is an IF block that re-ORGs over retail words.  The MOD_*      ;;
;;  switches come from options.asm, which tools/tron_build.py writes into   ;;
;;  build/ for every build.  With every switch at 0 the output is           ;;
;;  byte-identical to the retail cartridge (CRC32 CA447BBD).                ;;
;;                                                                           ;;
;;  Mods marked "(Hack.cfg)" reproduce the jzIntv [macro] patches from      ;;
;;  "Tron Deadly Discs (Hack).cfg".                                         ;;
;; ======================================================================== ;;

        INCLUDE "options.asm"

;; ------------------------------------------------------------------------ ;;
;;  Colors (Hack.cfg)                                                       ;;
;; ------------------------------------------------------------------------ ;;
        IF MOD_COLORS
        ORG     Init_Tron               ; $50F9 attr word
        DECLE   $0055           ; Tron: light blue (retail $0042 red)
        ORG     Init_TronDisc           ; $5109 attr word
        DECLE   $0081           ; Tron's disc: blue (retail $0086 yellow)
        ORG     SpawnWave + $25         ; $5C2A: low word of MVII #$1855 (warrior attr)
        DECLE   $0054           ; Warriors: pink (retail $0055 light blue)
        ORG     Init_EnemyDisc          ; $5DB4 attr word
        DECLE   $0080           ; Enemy discs: black (retail $0081 blue)
        ENDI

;; ------------------------------------------------------------------------ ;;
;;  Start with a big score (Hack.cfg)                                       ;;
;;  Game init at $5B43 loads R4=$10, stores it to $0119, then clears        ;;
;;  $012D/$0317/$0318.  Reordered so $10 also lands in score high word      ;;
;;  $0317 before the CLRR.  Score display shows 0, but Guards appear at     ;;
;;  once because the game thinks you are past their threshold.              ;;
;; ------------------------------------------------------------------------ ;;
        IF MOD_START_SCORE
        ORG     $5B47
        MVO     R4,     $0317   ; score high word = $10
        CLRR    R4
        MVO     R4,     $012D
        ENDI

;; ------------------------------------------------------------------------ ;;
;;  First point-value tier = 10,000 (Hack.cfg)                              ;;
;; ------------------------------------------------------------------------ ;;
        IF MOD_POINT_TIER
        ORG     PointsByLevel           ; $583C: level 0 entry
        DECLE   1000            ; retail 5
        ENDI

;; ------------------------------------------------------------------------ ;;
;;  Jump straight to the highest point tier (Hack.cfg, commented out there) ;;
;; ------------------------------------------------------------------------ ;;
        IF MOD_TOP_TIER
        ORG     $5F32
        DECLE   $0204           ; BNEQ L_5F60 -> BEQ L_5F60
        ENDI

;; ------------------------------------------------------------------------ ;;
;;  Swap score high/low word stores (Hack.cfg, commented out there)         ;;
;;  Score runs into the 9-figure range quickly.                             ;;
;; ------------------------------------------------------------------------ ;;
        IF MOD_CROSS_SCORE
        ORG     $5F3D
        MVO     R0,     $0317   ; retail: MVO R0, $0318
        MVO     R1,     $0318   ; retail: MVO R1, $0317
        ENDI

;; ------------------------------------------------------------------------ ;;
;;  Recognizer eye: remove shield graphic (Hack.cfg)                        ;;
;; ------------------------------------------------------------------------ ;;
        IF MOD_RECOG_NO_SHIELD
        ORG     MobGraphics + 8 * $32   ; $531D: pictures $32-$33 (TypeRecogShield)
        DECLE   0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0
        ENDI

;; ------------------------------------------------------------------------ ;;
;;  Recognizer eye: the gap beside it stays open                            ;;
;; ------------------------------------------------------------------------ ;;
;;  Retail's shield picture has two pixels that step up and down at the     ;;
;;  ends of the gap, and touching the shield destroys a disc.  Without them ;;
;;  a disc level with the gap reaches the eye.  A pink eye still breaks it. ;;
        IF MOD_RECOG_OPEN_GAP
        ORG     MobGraphics + 8 * $32 + 2       ; $531F (retail $42)
        DECLE   $00
        ORG     MobGraphics + 8 * $33 + 3       ; $5328 (retail $42)
        DECLE   $00
        ENDI

;; ------------------------------------------------------------------------ ;;
;;  Recognizer eye: bigger, easier to hit (Hack.cfg)                        ;;
;; ------------------------------------------------------------------------ ;;
        IF MOD_RECOG_BIG_EYE
;;  Words $532F/$5337/$533F/$5347 (the eye's own rows) are left as-is.     ;;
        ORG     MobGraphics + 8 * $34   ; $532D: pictures $34-$37 (TypeRecogEye)
        DECLE   $7E, $FF
        ORG     $5330
        DECLE   $FF, $FF, $FF
        ORG     $5335
        DECLE   $7E, $FF
        ORG     $5338
        DECLE   $FF, $FF, $FF
        ORG     $533D
        DECLE   $7E, $FF
        ORG     $5340
        DECLE   $FF, $FF, $FF
        ORG     $5345
        DECLE   $7E, $FF
        ORG     $5348
        DECLE   $FF, $FF, $FF
        ENDI

;; ------------------------------------------------------------------------ ;;
;;  "GAME OVER" -> "DEREZZED!" (Hack.cfg)                                   ;;
;; ------------------------------------------------------------------------ ;;
        IF MOD_DEREZZED
        ORG     PrintGameOver + $0F     ; $5877: the inline string
        STRING  "DEREZZED!"     ; same 9 words, existing $0000 terminator kept
        ENDI

;; ------------------------------------------------------------------------ ;;
;;  Tron runs about 25% faster (measured below level 8; the other levels    ;;
;;  are unconfirmed).  Enemy speeds matched retail in wave 1.  The low byte  ;;
;;  of Obj0_Speed is both his speed and his energy: HitTron subtracts from   ;;
;;  it and kills him at 0 or below, so he is tougher.  Each hit also slows   ;;
;;  his disc, so surviving more hits can leave it slower than retail can.    ;;
;; ------------------------------------------------------------------------ ;;
        IF MOD_TRON_SPEED
        ORG     Init_Tron + $0E                 ; $5107: game start, both halves
        DECLE   $0013, $0013    ; (retail $000F, $000F)
        ORG     SetTronSpeedByLevel + $01       ; $5453
        DECLE   $0013           ; below level 8 (retail $000F)
        ORG     SetTronSpeedByLevel + $09       ; $545B
        DECLE   $0019           ; levels 8-13 (retail $0014)
        ORG     SetTronSpeedByLevel + $0F       ; $5461
        DECLE   $001F           ; level 14 up (retail $0019)
        ENDI

;; ------------------------------------------------------------------------ ;;
;;  Tron slides along the side walls.  Retail stops him dead on touching     ;;
;;  one and then ignores directions: straight up and down at the left wall,  ;;
;;  up at the right one.  This drops that filter (its words hold WallSlide), ;;
;;  puts him back on the wall's slanted edge and keeps his up/down speed.    ;;
;;  Doors still work, but only when he moves toward one.                     ;;
;; ------------------------------------------------------------------------ ;;
        IF MOD_WALL_SLIDE
        ORG     $556A                   ; in SetPairDirection: the filter, to $558A
        B       SetPairDirection_558B
WallSlide:                              ; R1 -> Tron's velocity word
        MVI     ArgB,   R0              ; his Y
        SUBI    #9,     R0
        SLR     R0,     2
        SLR     R0,     1               ; R0 = how many 8-line steps down the slope
        SUBI    #2,     R1
        MVI@    R1,     R2              ; X, pixels in the high byte: negative on the right half
        TSTR    R2
        BMI     WallSlideRight
        NEGR    R0
        SUBI    #$7F,   R0              ; left edge is $14 - steps
WallSlideRight:
        ADDI    #$93,   R0              ; right edge is $93 + steps
        SWAP    R0,     1
        MVO@    R0,     R1
        ADDI    #2,     R1
        MVI@    R1,     R0
        ANDI    #$FF,   R0              ; no sideways speed
        MVO@    R0,     R1
        B       Tick1_5E9F
WallSlideEnd:
        ORG     Tick1_5ED7              ; to $5EE3: Tron is past a side wall's edge
        MVI@    R1,     R0
        SWAP    R0,     1
        ANDI    #$FF,   R0
        BEQ     WallSlide               ; only moving up or down
        JSR     R5,     DoorHit
        BC      Tick1_5E9F
        B       WallSlide
        ENDI

;; ------------------------------------------------------------------------ ;;
;;  tron.bin variant: the branch at $56EB in L_56CE (hit/collision test,    ;;
;;  result in carry) goes to CLRC instead of SETC when the object's type    ;;
;;  field (R1+5) is not 4.  Unknown whether this is a bad dump or a hack.   ;;
;; ------------------------------------------------------------------------ ;;
        IF MOD_TRONBIN_BRANCH
        ORG     HitTest + $1D           ; $56EB
        BNEQ    HitTest_No
        ENDI
