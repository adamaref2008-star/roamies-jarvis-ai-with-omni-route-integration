package dev.skyforge.ai.mixin;

import dev.skyforge.suit.DeployStyle;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.Weapon;
import java.util.List;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Mutable;
import org.spongepowered.asm.mixin.gen.Accessor;

/** Lets a blank suit's numbers be filled in while the game runs. */
@Mixin(value = Suit.class, remap = false)
public interface SuitFields {
   @Mutable
   @Accessor("displayName")
   void ai$displayName(String value);

   @Mutable
   @Accessor("capacity")
   void ai$capacity(int value);

   @Mutable
   @Accessor("regen")
   void ai$regen(float value);

   @Mutable
   @Accessor("cruise")
   void ai$cruise(float value);

   @Mutable
   @Accessor("boost")
   void ai$boost(float value);

   @Mutable
   @Accessor("accel")
   void ai$accel(float value);

   @Mutable
   @Accessor("iceAltitude")
   void ai$iceAltitude(int value);

   @Mutable
   @Accessor("missiles")
   void ai$missiles(int value);

   @Mutable
   @Accessor("homing")
   void ai$homing(boolean value);

   @Mutable
   @Accessor("lance")
   void ai$lance(boolean value);

   @Mutable
   @Accessor("helmet")
   void ai$helmet(int value);

   @Mutable
   @Accessor("chest")
   void ai$chest(int value);

   @Mutable
   @Accessor("legs")
   void ai$legs(int value);

   @Mutable
   @Accessor("boots")
   void ai$boots(int value);

   @Mutable
   @Accessor("toughness")
   void ai$toughness(float value);

   @Mutable
   @Accessor("knockback")
   void ai$knockback(float value);

   @Mutable
   @Accessor("durability")
   void ai$durability(int value);

   @Mutable
   @Accessor("style")
   void ai$style(DeployStyle value);

   @Mutable
   @Accessor("weapons")
   void ai$weapons(List<Weapon> value);
}
