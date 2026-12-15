# Finding where a setting lives: the one-change test save

When a setting isn't in the map, or you want to confirm the map on another model or firmware,
let the device tell you. Comparing two unrelated profiles doesn't work: imports, rescaling and
save-time measurements change dozens of bytes at once. Instead, make two saves that differ in
exactly one thing.

## Steps

1. Load any profile on the device.
2. **Save it immediately, changing nothing**, as a new profile, e.g. `base`.
3. Change exactly **one** setting.
4. Save again as a new profile, e.g. `changed`.
5. Compare them:

   ```
   tinklebud diff base.rt6 changed.rt6
   ```

`diff` lists mapped settings that changed by name, then every other differing byte range as body
offsets. Ignore the CRC (file bytes 32–33, not shown) and the save-time measurements near the end
of the body. What's left is your setting.

To learn a setting's encoding, repeat steps 3–5 with two or three different values.

## Worked example: HDR on the 6X CE

The first attempt compared an imported 4K profile with a 6X save of it with HDR turned off.
Over 130 bytes differed, because the import had rescaled everything for 1080p output. Saving the
same imported profile again with **no** changes, then diffing the two saves, left a single mapped
difference:

```
hdmi-output.hdr: HDR10 [8-bit]  ->  Off
```

That's body offset 592 (file offset 720): 1 for HDR10, 0 for Off, the same as Cruller's RT4K map.
`tinklebud set base.rt6 hdmi-output.hdr=Off -o x.rt6` reproduces it, changing only that byte
and the CRC.

## Tips

- Keep test saves in their own folder so they're easy to delete afterwards.
- One change per save. Two changes in one save can't be told apart.
- Some settings are kept **per input mode** (crop, scaling and the ADC settings). Test with the
  console connected and running, so the device stores them under the right mode.
