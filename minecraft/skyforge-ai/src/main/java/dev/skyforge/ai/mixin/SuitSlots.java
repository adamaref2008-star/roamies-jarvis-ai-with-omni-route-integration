package dev.skyforge.ai.mixin;

import dev.skyforge.ai.forge.Forge;
import dev.skyforge.ai.forge.Slots;
import dev.skyforge.suit.DeployStyle;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.Weapon;
import java.util.Arrays;
import java.util.List;
import org.spongepowered.asm.mixin.Final;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Mutable;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.gen.Invoker;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/** Adds the blank suits to the end of the list, so every stock suit keeps its place. */
@Mixin(value = Suit.class, remap = false)
public abstract class SuitSlots {
   @Shadow
   @Final
   @Mutable
   private static Suit[] $VALUES;

   @Invoker("<init>")
   private static Suit ai$make(String constant, int ordinal, String id, String name, int capacity, float regen, float cruise, float boost,
      float accel, int ice, int missiles, boolean homing, boolean lance, int helmet, int chest, int legs, int boots, float toughness,
      float knockback, int durability, DeployStyle style, List<Weapon> weapons) {
      throw new AssertionError();
   }

   @Inject(method = "<clinit>", at = @At("TAIL"))
   private static void ai$slots(CallbackInfo ci) {
      int first = $VALUES.length;
      Suit[] all = Arrays.copyOf($VALUES, first + Slots.COUNT);
      for (int i = 0; i < Slots.COUNT; i++) {
         all[first + i] = ai$make("FORGE" + (i + 1), first + i, Slots.id(i), "Blank Frame " + (i + 1), 3000, 2, 0.9F, 2, 0.11F, 190, 0,
            false, false, 3, 8, 6, 3, 2, 0.1F, 55, DeployStyle.SEQUENCE, List.of(Weapon.PULSE));
      }
      $VALUES = all;
   }

   @Inject(method = "nano", at = @At("HEAD"), cancellable = true)
   private void ai$nano(CallbackInfoReturnable<Boolean> cir) {
      Suit base = Forge.base((Suit)(Object)this);
      if (base != (Object)this) {
         cir.setReturnValue(base.nano());
      }
   }

   @Inject(method = "triad", at = @At("HEAD"), cancellable = true)
   private void ai$triad(CallbackInfoReturnable<Boolean> cir) {
      Suit base = Forge.base((Suit)(Object)this);
      if (base != (Object)this) {
         cir.setReturnValue(base.triad());
      }
   }

   @Inject(method = "coreTier", at = @At("HEAD"), cancellable = true)
   private void ai$coreTier(CallbackInfoReturnable<Integer> cir) {
      if (Forge.slot((Suit)(Object)this) >= 0) {
         var b = Forge.of((Suit)(Object)this);
         cir.setReturnValue(b == null ? 2 : b.core);
      }
   }

   @Inject(method = "spaceTier", at = @At("HEAD"), cancellable = true)
   private void ai$spaceTier(CallbackInfoReturnable<Integer> cir) {
      if (Forge.slot((Suit)(Object)this) >= 0) {
         var b = Forge.of((Suit)(Object)this);
         cir.setReturnValue(b == null ? 0 : b.space);
      }
   }
}
